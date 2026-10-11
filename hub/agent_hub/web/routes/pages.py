"""Web UI pages. Every state change: POST + CSRF, then redirect with a message key (no reflected text)."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import semver
from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import delete, func, select, update

from agent_hub.auth import tokens as token_service
from agent_hub.auth import users as user_service
from agent_hub.auth.principal import ALL_SCOPES, SCOPE_ADMIN, SCOPE_DESCRIPTIONS, Action, Principal, authorize
from agent_hub.catalogs import marketplace, service, skill_lint, skill_upload
from agent_hub.catalogs.routes import storage_of
from agent_hub.catalogs.service import SLUG_RE
from agent_hub.catalogs.zipcheck import MAX_ZIP_BYTES, ArchiveError
from agent_hub.db.models import (
    AllowedUser,
    ApiToken,
    AuditEvent,
    Catalog,
    Consent,
    Grant,
    Group,
    GroupMember,
    OAuthClient,
    OAuthToken,
    Plugin,
    PluginVersion,
    SkillDraft,
    User,
)
from agent_hub.security import audit
from agent_hub.web.deps import CSRF, DB, SettingsDep, WebAdmin, WebUser, render, safe_next

router = APIRouter(tags=["web"], include_in_schema=False)

MESSAGES = {
    "token-revoked": ("success", "Token revoked. Anything using it stops working now."),
    "catalog-created": ("success", "Catalog created."),
    "published": ("success", "New version published. Clients pick it up on their next refresh."),
    "skill-added": (
        "success",
        "Skill added in a new plugin version. Claude Code updates on its next refresh; MCP clients see it now.",
    ),
    "draft-saved": ("success", "Draft saved in your inbox. Review it, then add it to a plugin."),
    "draft-discarded": ("success", "Draft discarded."),
    "drafts-promoted": (
        "success",
        "Drafts added in a new plugin version. Copy it into git with agent-hub export-plugin "
        "so the next CI release keeps them.",
    ),
    "yanked": ("success", "Version yanked. It no longer appears in the marketplace."),
    "pinned": ("success", "Pin saved."),
    "unpinned": ("success", "Pin removed. The latest version is served again."),
    "app-revoked": ("success", "Access removed. The app must ask again to reconnect."),
    "app-disabled": ("success", "App disabled for everyone."),
    "app-enabled": ("success", "App enabled."),
    "user-allowed": ("success", "User added. They can sign in with GitHub now."),
    "user-removed": ("success", "User removed and all of their sessions and tokens revoked."),
    "admin-changed": ("success", "Admin role updated."),
    "group-created": ("success", "Group created."),
    "member-added": ("success", "Member added."),
    "member-removed": ("success", "Member removed."),
    "grant-added": ("success", "Access granted."),
    "grant-removed": ("success", "Access removed."),
    "error-input": ("danger", "Check the form: a value is missing or not valid."),
    "error-self": ("danger", "You cannot do that to your own account."),
    "error-exists": ("danger", "That already exists."),
}


def _message(request: Request) -> tuple[str, str] | None:
    key = request.query_params.get("msg", "")
    return MESSAGES.get(key)


def _describe(finding: skill_lint.Finding) -> str:
    where = f" ({finding.path}:{finding.line})" if finding.line else ""
    return f"{finding.message}{where}"


def back(path: str, msg: str) -> RedirectResponse:
    return RedirectResponse(f"{path}?msg={msg}", status_code=303)


def _deny(decision_allowed: bool) -> None:
    if not decision_allowed:
        raise HTTPException(404)


async def _catalog_or_404(db: DB, principal: Principal, slug: str) -> Catalog:
    _deny(authorize(principal, Action.CATALOG_READ, slug).allowed)
    cat = await service.get_catalog(db, slug)
    if cat is None:
        raise HTTPException(404)
    return cat


# ---------------------------------------------------------------- dashboard


@router.get("/")
async def dashboard(request: Request, db: DB, user: WebUser, settings: SettingsDep) -> Response:
    catalogs = user.readable_catalogs()
    current = await service.current_plugins(db, catalogs)
    skills = await service.items_for(db, [c.version.id for c in current], "skill")
    soon = datetime.now(UTC) + timedelta(days=14)
    expiring = (
        await db.scalars(
            select(ApiToken).where(
                ApiToken.user_id == user.user_id, ApiToken.revoked_at.is_(None), ApiToken.expires_at < soon
            )
        )
    ).all()
    activity = (
        await db.scalars(
            select(AuditEvent).where(AuditEvent.actor_user_id == user.user_id).order_by(AuditEvent.at.desc()).limit(8)
        )
    ).all()
    draft_count = await db.scalar(
        select(func.count()).select_from(SkillDraft).where(SkillDraft.user_id == user.user_id)
    )
    return render(
        request,
        "dashboard.html",
        {
            "principal": user,
            "catalog_count": len(catalogs),
            "plugin_count": len(current),
            "skill_count": len(skills),
            "expiring": expiring,
            "activity": activity,
            "draft_count": draft_count or 0,
            "now": datetime.now(UTC),
            "marketplace_url": f"{settings.base_url}/m/standards/marketplace.json",
        },
    )


@router.post("/theme", dependencies=[CSRF])
async def set_theme(request: Request, theme: str = Form("system")) -> Response:
    value = theme if theme in ("light", "dark", "system") else "system"
    referer = request.headers.get("referer", "/")
    back_to = safe_next("/" + referer.split("://", 1)[-1].split("/", 1)[-1] if "://" in referer else referer)
    response = RedirectResponse(back_to, status_code=303)
    response.set_cookie("ah_theme", value, max_age=365 * 86400, path="/", secure=True, httponly=True, samesite="lax")
    return response


# ---------------------------------------------------------------- catalogs and plugins


@router.get("/catalogs")
async def catalogs_page(request: Request, db: DB, user: WebUser, settings: SettingsDep) -> Response:
    rows = (
        await db.scalars(
            select(Catalog)
            .where(Catalog.slug.in_(user.readable_catalogs()))
            .order_by(Catalog.kind.desc(), Catalog.slug)
        )
    ).all()
    counts: dict[str, int] = {}
    for cur in await service.current_plugins(db, [c.slug for c in rows]):
        counts[cur.catalog.slug] = counts.get(cur.catalog.slug, 0) + 1
    return render(
        request,
        "catalogs.html",
        {
            "catalogs": rows,
            "counts": counts,
            "principal": user,
            "message": _message(request),
            "base": settings.base_url,
        },
    )


@router.post("/catalogs", dependencies=[CSRF])
async def create_catalog(
    request: Request,
    db: DB,
    user: WebAdmin,
    slug: str = Form(""),
    display_name: str = Form(""),
    kind: str = Form("client"),
) -> Response:
    slug = slug.strip().lower()
    if kind not in ("standards", "client") or not display_name.strip() or not slug:
        return back("/catalogs", "error-input")
    if kind == "client" and not slug.startswith("client-"):
        slug = f"client-{slug}"
    if not SLUG_RE.match(slug):
        return back("/catalogs", "error-input")
    if await service.get_catalog(db, slug) is not None:
        return back("/catalogs", "error-exists")
    db.add(Catalog(slug=slug, kind=kind, display_name=display_name.strip()[:200]))
    await audit.record(
        db, "catalog.created", request=request, actor_user_id=user.user_id, target_type="catalog", target_id=slug
    )
    return back(f"/catalogs/{slug}", "catalog-created")


@router.get("/catalogs/{slug}")
async def catalog_page(slug: str, request: Request, db: DB, user: WebUser, settings: SettingsDep) -> Response:
    cat = await _catalog_or_404(db, user, slug)
    current = await service.current_plugins(db, [slug])
    items = await service.items_for(db, [c.version.id for c in current])
    by_version: dict[uuid.UUID, list[Any]] = {}
    for item in items:
        by_version.setdefault(item.plugin_version_id, []).append(item)
    return render(
        request,
        "catalog.html",
        {
            "catalog": cat,
            "plugins": current,
            "items": by_version,
            "principal": user,
            "message": _message(request),
            "can_publish": authorize(user, Action.PUBLISH, slug).allowed,
            "can_admin": authorize(user, Action.CATALOG_ADMIN, slug).allowed,
            "marketplace_url": f"{settings.base_url}/m/{slug}/marketplace.json",
            "marketplace_name": marketplace.marketplace_name(slug),
        },
    )


@router.post("/catalogs/{slug}/upload", dependencies=[CSRF])
async def upload_plugin(
    slug: str, request: Request, db: DB, user: WebUser, file: Annotated[UploadFile, File()]
) -> Response:
    cat = await _catalog_or_404(db, user, slug)
    if not authorize(user, Action.PUBLISH, slug).allowed:
        raise HTTPException(403, "publisher role required")
    data = await file.read(MAX_ZIP_BYTES + 1)
    try:
        result = await service.publish(
            db,
            storage_of(request),
            cat,
            data,
            user_id=user.user_id,
            may_create=authorize(user, Action.CATALOG_ADMIN, slug).allowed,
        )
    except service.PublishError as exc:
        await db.rollback()
        return render(request, "error.html", {"title": "Upload rejected", "message": exc.message}, exc.status)
    await audit.record(
        db,
        "plugin.published",
        request=request,
        actor_user_id=user.user_id,
        target_type="plugin_version",
        target_id=f"{slug}/{result.plugin.name}@{result.version.version}",
        meta={"via": "ui", "sha256": result.version.sha256},
    )
    return back(f"/catalogs/{slug}/{result.plugin.name}", "published")


async def _plugin_or_404(db: DB, user: Principal, slug: str, name: str) -> tuple[Catalog, Plugin]:
    cat = await _catalog_or_404(db, user, slug)
    plugin = await db.scalar(select(Plugin).where(Plugin.catalog_id == cat.id, Plugin.name == name))
    if plugin is None:
        raise HTTPException(404)
    return cat, plugin


@router.get("/catalogs/{slug}/{name}")
async def plugin_page(slug: str, name: str, request: Request, db: DB, user: WebUser, settings: SettingsDep) -> Response:
    cat, plugin = await _plugin_or_404(db, user, slug, name)
    versions = (await db.scalars(select(PluginVersion).where(PluginVersion.plugin_id == plugin.id))).all()
    versions = sorted(versions, key=lambda v: semver.Version.parse(v.version), reverse=True)
    current = next((c for c in await service.current_plugins(db, [slug]) if c.plugin.id == plugin.id), None)
    items = await service.items_for(db, [current.version.id]) if current else []
    return render(
        request,
        "plugin.html",
        {
            "catalog": cat,
            "plugin": plugin,
            "versions": versions,
            "current": current,
            "items": items,
            "principal": user,
            "message": _message(request),
            "base": settings.base_url,
            "can_publish": authorize(user, Action.PUBLISH, slug).allowed,
            "can_admin": authorize(user, Action.CATALOG_ADMIN, slug).allowed,
            "next_patch": skill_upload.next_version([v.version for v in versions], "patch"),
            "next_minor": skill_upload.next_version([v.version for v in versions], "minor"),
        },
    )


@router.post("/catalogs/{slug}/{name}/skills", dependencies=[CSRF])
async def add_skill(
    slug: str,
    name: str,
    request: Request,
    db: DB,
    user: WebUser,
    file: Annotated[UploadFile, File()],
    bump: Annotated[str, Form()] = "minor",
) -> Response:
    cat, plugin = await _plugin_or_404(db, user, slug, name)
    if not authorize(user, Action.PUBLISH, slug).allowed:
        raise HTTPException(403, "publisher role required")
    base, versions = await service.base_version(db, slug, plugin)
    if base is None:
        raise HTTPException(404)
    try:
        skill = skill_upload.read_skill(await file.read(skill_upload.MAX_SKILL_BYTES + 1))
        if found := skill_lint.blockers(skill_lint.lint(skill)):
            raise ArchiveError("; ".join(_describe(f) for f in found))
        new_version = skill_upload.next_version(versions, "patch" if bump == "patch" else "minor")
        data = skill_upload.with_skill(
            storage_of(request).get(base.storage_key), base.root_prefix, skill, new_version, user.login
        )
        result = await service.publish(db, storage_of(request), cat, data, user_id=user.user_id, may_create=False)
    except (ArchiveError, service.PublishError) as exc:
        await db.rollback()
        message = exc.message if isinstance(exc, service.PublishError) else str(exc)
        return render(request, "error.html", {"title": "Skill upload rejected", "message": message}, 422)
    await audit.record(
        db,
        "plugin.skill_added",
        request=request,
        actor_user_id=user.user_id,
        target_type="plugin_version",
        target_id=f"{slug}/{name}@{result.version.version}",
        meta={"skill": skill.name, "base": base.version},
    )
    return back(f"/catalogs/{slug}/{name}", "skill-added")


@router.post("/catalogs/{slug}/{name}/yank", dependencies=[CSRF])
async def yank_version(
    slug: str, name: str, request: Request, db: DB, user: WebUser, version: str = Form(""), reason: str = Form("")
) -> Response:
    _, plugin = await _plugin_or_404(db, user, slug, name)
    if not authorize(user, Action.PUBLISH, slug).allowed:
        raise HTTPException(403, "publisher role required")
    ver = await db.scalar(
        select(PluginVersion).where(PluginVersion.plugin_id == plugin.id, PluginVersion.version == version)
    )
    if ver is None or len(reason.strip()) < 3:
        return back(f"/catalogs/{slug}/{name}", "error-input")
    await service.yank(db, ver, reason.strip())
    await audit.record(
        db,
        "plugin.yanked",
        request=request,
        actor_user_id=user.user_id,
        target_type="plugin_version",
        target_id=f"{slug}/{name}@{version}",
        meta={"reason": reason[:200]},
    )
    return back(f"/catalogs/{slug}/{name}", "yanked")


@router.post("/catalogs/{slug}/{name}/pin", dependencies=[CSRF])
async def pin_version(
    slug: str, name: str, request: Request, db: DB, user: WebUser, version: str = Form("")
) -> Response:
    cat, plugin = await _plugin_or_404(db, user, slug, name)
    if not authorize(user, Action.CATALOG_ADMIN, slug).allowed:
        raise HTTPException(403, "catalog admin role required")
    if version and await service.find_version(db, slug, name, version) is None:
        return back(f"/catalogs/{slug}/{name}", "error-input")
    await service.set_pin(db, cat, plugin, version or None)
    await audit.record(
        db,
        "plugin.pinned" if version else "plugin.unpinned",
        request=request,
        actor_user_id=user.user_id,
        target_type="plugin",
        target_id=f"{slug}/{name}",
        meta={"version": version},
    )
    return back(f"/catalogs/{slug}/{name}", "pinned" if version else "unpinned")


# ---------------------------------------------------------------- tokens


@router.get("/tokens")
async def tokens_page(request: Request, db: DB, user: WebUser) -> Response:
    rows = (
        await db.scalars(select(ApiToken).where(ApiToken.user_id == user.user_id).order_by(ApiToken.created_at.desc()))
    ).all()
    scopes = [s for s in ALL_SCOPES if s != SCOPE_ADMIN or user.is_admin]
    return render(
        request,
        "tokens.html",
        {
            "tokens": rows,
            "scopes": [(s, SCOPE_DESCRIPTIONS[s]) for s in scopes],
            "catalogs": user.readable_catalogs(),
            "message": _message(request),
            "created": None,
            "now": datetime.now(UTC),
        },
    )


@router.post("/tokens", dependencies=[CSRF])
async def create_token(request: Request, db: DB, user: WebUser) -> Response:
    form = await request.form()
    name = str(form.get("name", "")).strip()
    scopes = [str(s) for s in form.getlist("scopes") if s in ALL_SCOPES and (s != SCOPE_ADMIN or user.is_admin)]
    catalogs = [str(c) for c in form.getlist("catalogs") if c in user.readable_catalogs()]
    try:
        days = int(str(form.get("days", "90")))
    except ValueError:
        days = 0
    if not name or not scopes or not 1 <= days <= token_service.PAT_MAX_DAYS:
        return back("/tokens", "error-input")
    created = await token_service.create_pat(
        db, user_id=user.user_id, name=name, scopes=scopes, catalogs=catalogs or None, days=days
    )
    await audit.record(
        db,
        "pat.created",
        request=request,
        actor_user_id=user.user_id,
        target_type="api_token",
        target_id=str(created.record.id),
        meta={"scopes": scopes, "catalogs": catalogs or "all"},
    )
    rows = (
        await db.scalars(select(ApiToken).where(ApiToken.user_id == user.user_id).order_by(ApiToken.created_at.desc()))
    ).all()
    available = [s for s in ALL_SCOPES if s != SCOPE_ADMIN or user.is_admin]
    response = render(
        request,
        "tokens.html",
        {
            "tokens": rows,
            "scopes": [(s, SCOPE_DESCRIPTIONS[s]) for s in available],
            "catalogs": user.readable_catalogs(),
            "message": None,
            "created": created.token,
            "now": datetime.now(UTC),
        },
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.post("/tokens/{token_id}/revoke", dependencies=[CSRF])
async def revoke_token(token_id: uuid.UUID, request: Request, db: DB, user: WebUser) -> Response:
    row = await db.scalar(select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == user.user_id))
    if row is None:
        raise HTTPException(404)
    row.revoked_at = row.revoked_at or datetime.now(UTC)
    await audit.record(
        db, "pat.revoked", request=request, actor_user_id=user.user_id, target_type="api_token", target_id=str(token_id)
    )
    return back("/tokens", "token-revoked")


# ---------------------------------------------------------------- connected apps


@router.get("/apps")
async def apps_page(request: Request, db: DB, user: WebUser) -> Response:
    mine = (
        await db.execute(
            select(Consent, OAuthClient)
            .join(OAuthClient, OAuthClient.client_id == Consent.client_id)
            .where(Consent.user_id == user.user_id)
            .order_by(Consent.granted_at.desc())
        )
    ).all()
    clients = []
    if user.is_admin:
        token_counts = dict(
            (
                await db.execute(
                    select(OAuthToken.client_id, func.count())
                    .where(OAuthToken.revoked_at.is_(None))
                    .group_by(OAuthToken.client_id)
                )
            ).all()
        )
        for client in (await db.scalars(select(OAuthClient).order_by(OAuthClient.created_at.desc()))).all():
            clients.append((client, token_counts.get(client.client_id, 0)))
    return render(
        request, "apps.html", {"mine": mine, "clients": clients, "principal": user, "message": _message(request)}
    )


@router.post("/apps/{client_uuid}/revoke", dependencies=[CSRF])
async def revoke_app(client_uuid: uuid.UUID, request: Request, db: DB, user: WebUser) -> Response:
    client = await db.get(OAuthClient, client_uuid)
    if client is None:
        raise HTTPException(404)
    await db.execute(delete(Consent).where(Consent.user_id == user.user_id, Consent.client_id == client.client_id))
    await db.execute(
        update(OAuthToken)
        .where(
            OAuthToken.user_id == user.user_id,
            OAuthToken.client_id == client.client_id,
            OAuthToken.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(UTC))
    )
    await audit.record(
        db, "oauth.consent.revoked", request=request, actor_user_id=user.user_id, actor_client_id=client.client_id
    )
    return back("/apps", "app-revoked")


@router.post("/apps/{client_uuid}/disable", dependencies=[CSRF])
async def disable_app(
    client_uuid: uuid.UUID, request: Request, db: DB, user: WebAdmin, enable: str = Form("")
) -> Response:
    client = await db.get(OAuthClient, client_uuid)
    if client is None or client.registered_via == "builtin":
        raise HTTPException(404)
    client.disabled_at = None if enable else datetime.now(UTC)
    if not enable:
        await db.execute(
            update(OAuthToken)
            .where(OAuthToken.client_id == client.client_id, OAuthToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
    await audit.record(
        db,
        "oauth.client." + ("enabled" if enable else "disabled"),
        request=request,
        actor_user_id=user.user_id,
        target_type="oauth_client",
        target_id=client.client_id,
    )
    return back("/apps", "app-enabled" if enable else "app-disabled")


# ---------------------------------------------------------------- users, groups, grants (admin)


@router.get("/users")
async def users_page(request: Request, db: DB, user: WebAdmin, settings: SettingsDep) -> Response:
    allowed = (await db.scalars(select(AllowedUser).order_by(AllowedUser.login))).all()
    users = {u.login: u for u in (await db.scalars(select(User))).all()}
    groups = (await db.scalars(select(Group).order_by(Group.slug))).all()
    members: dict[uuid.UUID, list[str]] = {}
    for m in (await db.scalars(select(GroupMember).order_by(GroupMember.login))).all():
        members.setdefault(m.group_id, []).append(m.login)
    grants = (
        await db.execute(
            select(Grant, Catalog, User, Group)
            .join(Catalog, Catalog.id == Grant.catalog_id)
            .outerjoin(User, User.id == Grant.user_id)
            .outerjoin(Group, Group.id == Grant.group_id)
            .order_by(Catalog.slug)
        )
    ).all()
    catalogs = (await db.scalars(select(Catalog).order_by(Catalog.slug))).all()
    logins = sorted({a.login for a in allowed} | set(users) | set(settings.admin_github_users))
    return render(
        request,
        "users.html",
        {
            "allowed": {a.login: a for a in allowed},
            "users": users,
            "logins": logins,
            "groups": groups,
            "members": members,
            "grants": grants,
            "catalogs": catalogs,
            "bootstrap": settings.admin_github_users,
            "principal": user,
            "message": _message(request),
        },
    )


def _clean_login(value: str) -> str:
    login = value.strip().lstrip("@").lower()
    return login if login and len(login) <= 39 and all(ch.isalnum() or ch == "-" for ch in login) else ""


@router.post("/users/allow", dependencies=[CSRF])
async def allow_user(request: Request, db: DB, user: WebAdmin, login: str = Form(""), note: str = Form("")) -> Response:
    clean = _clean_login(login)
    if not clean:
        return back("/users", "error-input")
    if await db.scalar(select(AllowedUser).where(AllowedUser.login == clean)) is None:
        db.add(AllowedUser(login=clean, note=note.strip()[:300] or None, added_by=user.user_id))
    existing = await db.scalar(select(User).where(User.login == clean))
    if existing is not None:
        existing.is_active = True
    await audit.record(
        db, "user.allowed", request=request, actor_user_id=user.user_id, target_type="github_user", target_id=clean
    )
    return back("/users", "user-allowed")


@router.post("/users/{login}/remove", dependencies=[CSRF])
async def remove_user(login: str, request: Request, db: DB, user: WebAdmin, settings: SettingsDep) -> Response:
    clean = _clean_login(login)
    if clean == user.login or clean in settings.admin_github_users:
        return back("/users", "error-self")
    await db.execute(delete(AllowedUser).where(AllowedUser.login == clean))
    target = await db.scalar(select(User).where(User.login == clean))
    if target is not None:
        await user_service.deactivate(db, target)
    await audit.record(
        db, "user.removed", request=request, actor_user_id=user.user_id, target_type="github_user", target_id=clean
    )
    return back("/users", "user-removed")


@router.post("/users/{login}/admin", dependencies=[CSRF])
async def toggle_admin(
    login: str, request: Request, db: DB, user: WebAdmin, settings: SettingsDep, make_admin: str = Form("")
) -> Response:
    clean = _clean_login(login)
    target = await db.scalar(select(User).where(User.login == clean))
    if target is None:
        raise HTTPException(404)
    if clean == user.login or (clean in settings.admin_github_users and not make_admin):
        return back("/users", "error-self")
    target.is_admin = bool(make_admin)
    await user_service.revoke_all_credentials(db, target.id)  # privilege change: rotate everything
    await audit.record(
        db,
        "user.admin_changed",
        request=request,
        actor_user_id=user.user_id,
        target_type="user",
        target_id=clean,
        meta={"is_admin": target.is_admin},
    )
    return back("/users", "admin-changed")


@router.post("/groups", dependencies=[CSRF])
async def create_group(
    request: Request, db: DB, user: WebAdmin, slug: str = Form(""), name: str = Form("")
) -> Response:
    clean = slug.strip().lower()
    if not SLUG_RE.match(clean) or not name.strip():
        return back("/users", "error-input")
    if await db.scalar(select(Group).where(Group.slug == clean)) is not None:
        return back("/users", "error-exists")
    db.add(Group(slug=clean, name=name.strip()[:200]))
    await audit.record(
        db, "group.created", request=request, actor_user_id=user.user_id, target_type="group", target_id=clean
    )
    return back("/users", "group-created")


@router.post("/groups/{slug}/members", dependencies=[CSRF])
async def add_member(slug: str, request: Request, db: DB, user: WebAdmin, login: str = Form("")) -> Response:
    group = await db.scalar(select(Group).where(Group.slug == slug))
    clean = _clean_login(login)
    if group is None or not clean:
        return back("/users", "error-input")
    if await db.scalar(select(GroupMember).where(GroupMember.group_id == group.id, GroupMember.login == clean)) is None:
        db.add(GroupMember(group_id=group.id, login=clean))
    await audit.record(
        db,
        "group.member_added",
        request=request,
        actor_user_id=user.user_id,
        target_type="group",
        target_id=slug,
        meta={"login": clean},
    )
    return back("/users", "member-added")


@router.post("/groups/{slug}/members/{login}/remove", dependencies=[CSRF])
async def remove_member(slug: str, login: str, request: Request, db: DB, user: WebAdmin) -> Response:
    group = await db.scalar(select(Group).where(Group.slug == slug))
    if group is None:
        raise HTTPException(404)
    await db.execute(delete(GroupMember).where(GroupMember.group_id == group.id, GroupMember.login == login.lower()))
    await audit.record(
        db,
        "group.member_removed",
        request=request,
        actor_user_id=user.user_id,
        target_type="group",
        target_id=slug,
        meta={"login": login},
    )
    return back("/users", "member-removed")


@router.post("/grants", dependencies=[CSRF])
async def add_grant(
    request: Request,
    db: DB,
    user: WebAdmin,
    catalog: str = Form(""),
    subject: str = Form(""),
    role: str = Form("reader"),
) -> Response:
    cat = await service.get_catalog(db, catalog)
    kind, _, value = subject.partition(":")
    if cat is None or role not in ("reader", "publisher", "admin") or kind not in ("user", "group"):
        return back("/users", "error-input")
    grant = Grant(catalog_id=cat.id, role=role)
    if kind == "user":
        target = await db.scalar(select(User).where(User.login == _clean_login(value)))
        if target is None:
            return back("/users", "error-input")
        grant.user_id = target.id
    else:
        group = await db.scalar(select(Group).where(Group.slug == value))
        if group is None:
            return back("/users", "error-input")
        grant.group_id = group.id
    db.add(grant)
    await audit.record(
        db,
        "grant.added",
        request=request,
        actor_user_id=user.user_id,
        target_type="catalog",
        target_id=catalog,
        meta={"subject": subject, "role": role},
    )
    return back("/users", "grant-added")


@router.post("/grants/{grant_id}/remove", dependencies=[CSRF])
async def remove_grant(grant_id: uuid.UUID, request: Request, db: DB, user: WebAdmin) -> Response:
    grant = await db.get(Grant, grant_id)
    if grant is None:
        raise HTTPException(404)
    await db.delete(grant)
    await audit.record(
        db, "grant.removed", request=request, actor_user_id=user.user_id, target_type="grant", target_id=str(grant_id)
    )
    return back("/users", "grant-removed")


# ---------------------------------------------------------------- audit (admin)

PAGE_SIZE = 50


@router.get("/audit")
async def audit_page(
    request: Request,
    db: DB,
    user: WebAdmin,
    action: Annotated[str, Query(max_length=80)] = "",
    actor: Annotated[str, Query(max_length=100)] = "",
    page: Annotated[int, Query(ge=1, le=1000)] = 1,
) -> Response:
    stmt = select(AuditEvent, User.login).outerjoin(User, User.id == AuditEvent.actor_user_id)
    if action:
        stmt = stmt.where(AuditEvent.action.startswith(action))
    if actor:
        stmt = stmt.where(User.login == actor.lower())
    rows = (
        await db.execute(stmt.order_by(AuditEvent.at.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE + 1))
    ).all()
    actions = (await db.scalars(select(AuditEvent.action).distinct().order_by(AuditEvent.action))).all()
    return render(
        request,
        "audit.html",
        {
            "events": rows[:PAGE_SIZE],
            "has_next": len(rows) > PAGE_SIZE,
            "page": page,
            "action": action,
            "actor": actor,
            "actions": actions,
        },
    )


# ---------------------------------------------------------------- connect guides

PROVIDERS = [
    ("claude-code", "Claude Code"),
    ("claude-ai", "claude.ai"),
    ("claude-api", "Claude API"),
    ("chatgpt", "ChatGPT"),
    ("openai-api", "OpenAI API"),
    ("codex", "Codex"),
    ("other", "Other MCP clients"),
]


@router.get("/connect")
async def connect_index(user: WebUser) -> Response:
    return RedirectResponse("/connect/claude-code", status_code=303)


@router.get("/connect/{provider}")
async def connect_page(provider: str, request: Request, user: WebUser, settings: SettingsDep) -> Response:
    if provider not in dict(PROVIDERS):
        raise HTTPException(404)
    return render(
        request,
        "connect.html",
        {
            "provider": provider,
            "providers": PROVIDERS,
            "base": settings.base_url,
            "catalogs": user.readable_catalogs(),
            "principal": user,
        },
    )
