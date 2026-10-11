"""Inbox pages: review skill drafts saved from chats and the CLI, then add them to a plugin or discard them."""

import uuid
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import select

from agent_hub.auth.principal import Action, Principal, authorize
from agent_hub.catalogs import drafts, service, skill_lint, skill_upload
from agent_hub.catalogs.routes import storage_of
from agent_hub.catalogs.zipcheck import ArchiveError
from agent_hub.db.models import Catalog, OAuthClient, Plugin, SkillDraft
from agent_hub.security import audit
from agent_hub.web.deps import CSRF, DB, WebUser, render
from agent_hub.web.routes.pages import MESSAGES, _describe, back

router = APIRouter(tags=["web"], include_in_schema=False)

PREVIEW_BYTES = 64 * 1024
SOURCE_LABELS = {"mcp": "a chat (MCP)", "api": "the CLI or API", "ui": "an upload"}


@dataclass(frozen=True)
class Targets:
    plugins: list[tuple[str, list[str]]]  # (catalog slug, plugin names you can publish to)
    new_in: list[str]  # catalogs where you can create plugins


async def _targets(db: DB, user: Principal) -> Targets:
    publishable = [c for c in user.readable_catalogs() if authorize(user, Action.PUBLISH, c).allowed]
    by_catalog: dict[str, list[str]] = {c: [] for c in publishable}
    for cur in await service.current_plugins(db, publishable):
        by_catalog[cur.catalog.slug].append(cur.plugin.name)
    return Targets(
        plugins=[(c, names) for c, names in by_catalog.items() if names],
        new_in=[c for c in publishable if authorize(user, Action.CATALOG_ADMIN, c).allowed],
    )


async def _client_names(db: DB, rows: list[SkillDraft]) -> dict[str, str]:
    ids = {r.client_id for r in rows if r.client_id}
    if not ids:
        return {}
    clients = (await db.scalars(select(OAuthClient).where(OAuthClient.client_id.in_(ids)))).all()
    return {c.client_id: c.name for c in clients}


def _message(request: Request) -> tuple[str, str] | None:
    return MESSAGES.get(request.query_params.get("msg", ""))


async def _draft_or_404(db: DB, user: Principal, draft_id: uuid.UUID) -> SkillDraft:
    draft = await drafts.get_for(db, user.user_id, draft_id)
    if draft is None:
        raise HTTPException(404)
    return draft


def _rejected(request: Request, title: str, message: str) -> Response:
    return render(request, "error.html", {"title": title, "message": message}, 422)


@router.get("/inbox")
async def inbox_page(request: Request, db: DB, user: WebUser) -> Response:
    rows = await drafts.list_for(db, user.user_id)
    return render(
        request,
        "inbox.html",
        {
            "drafts": rows,
            "clients": await _client_names(db, rows),
            "sources": SOURCE_LABELS,
            "targets": await _targets(db, user),
            "message": _message(request),
            "max_drafts": drafts.MAX_DRAFTS,
        },
    )


@router.get("/inbox/{draft_id}")
async def draft_page(draft_id: uuid.UUID, request: Request, db: DB, user: WebUser) -> Response:
    draft = await _draft_or_404(db, user, draft_id)
    skill = drafts.files_of(draft)
    files: list[dict[str, Any]] = []
    for path, data in sorted(skill.files.items(), key=lambda kv: (kv[0] != "SKILL.md", kv[0])):
        text = None
        if len(data) <= PREVIEW_BYTES:
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                text = None
        files.append({"path": path, "size": len(data), "text": text})
    return render(
        request,
        "draft.html",
        {
            "draft": draft,
            "files": files,
            "findings": skill_lint.lint(skill),
            "client": (await _client_names(db, [draft])).get(draft.client_id or ""),
            "sources": SOURCE_LABELS,
            "targets": await _targets(db, user),
            "message": _message(request),
        },
    )


@router.get("/inbox/{draft_id}/download")
async def download_draft(draft_id: uuid.UUID, db: DB, user: WebUser) -> Response:
    draft = await _draft_or_404(db, user, draft_id)
    return Response(
        draft.archive,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{draft.name}.skill"', "Cache-Control": "no-store"},
    )


@router.post("/inbox/upload", dependencies=[CSRF])
async def upload_draft(request: Request, db: DB, user: WebUser, file: Annotated[UploadFile, File()]) -> Response:
    try:
        skill = skill_upload.read_skill(await file.read(skill_upload.MAX_SKILL_BYTES + 1))
        saved = await drafts.save(db, user.user_id, skill, source="ui")
    except (ArchiveError, drafts.DraftError) as exc:
        await db.rollback()
        return _rejected(request, "Draft rejected", str(exc))
    draft_id = saved.draft.id
    await audit.record(
        db,
        "draft.saved",
        request=request,
        actor_user_id=user.user_id,
        target_type="skill_draft",
        target_id=skill.name,
        meta={"via": "ui", "status": saved.status, "files": len(skill.files)},
    )
    return back(f"/inbox/{draft_id}", "draft-saved")


@router.post("/inbox/{draft_id}/discard", dependencies=[CSRF])
async def discard_draft(draft_id: uuid.UUID, request: Request, db: DB, user: WebUser) -> Response:
    draft = await _draft_or_404(db, user, draft_id)
    name = draft.name
    await db.delete(draft)
    await audit.record(
        db, "draft.discarded", request=request, actor_user_id=user.user_id, target_type="skill_draft", target_id=name
    )
    return back("/inbox", "draft-discarded")


@router.post("/inbox/promote", dependencies=[CSRF])
async def promote_drafts(
    request: Request,
    db: DB,
    user: WebUser,
    target: Annotated[str, Form()] = "",
    bump: Annotated[str, Form()] = "minor",
    new_name: Annotated[str, Form()] = "",
    new_description: Annotated[str, Form()] = "",
) -> Response:
    form = await request.form()
    ids: list[uuid.UUID] = []
    for value in form.getlist("drafts"):
        try:
            ids.append(uuid.UUID(str(value)))
        except ValueError:
            return back("/inbox", "error-input")
    selected = await drafts.get_many(db, user.user_id, set(ids))
    if not selected or len(selected) != len(set(ids)):
        return back("/inbox", "error-input")
    creating = target.startswith("new:")
    slug, _, plugin_name = target.removeprefix("new:").partition("/")
    action = Action.CATALOG_ADMIN if creating else Action.PUBLISH
    if not authorize(user, action, slug).allowed:
        raise HTTPException(404)
    cat = await db.scalar(select(Catalog).where(Catalog.slug == slug))
    if cat is None:
        raise HTTPException(404)
    names = [d.name for d in selected]
    for d in selected:
        if found := skill_lint.blockers(skill_lint.lint(drafts.files_of(d))):
            return _rejected(request, f"{d.name} cannot be added yet", "; ".join(_describe(f) for f in found))
    try:
        if creating:
            result = await drafts.promote_new(
                db,
                storage_of(request),
                cat,
                new_name,
                new_description,
                selected,
                actor=user.login,
                user_id=user.user_id,
            )
        else:
            plugin = await db.scalar(select(Plugin).where(Plugin.catalog_id == cat.id, Plugin.name == plugin_name))
            if plugin is None:
                raise HTTPException(404)
            result = await drafts.promote(
                db, storage_of(request), cat, plugin, selected, bump=bump, actor=user.login, user_id=user.user_id
            )
    except (ArchiveError, drafts.DraftError, service.PublishError) as exc:
        await db.rollback()
        message = exc.message if isinstance(exc, service.PublishError) else str(exc)
        return _rejected(request, "Could not add the drafts", message)
    plugin_name, version = result.plugin.name, result.version.version
    await audit.record(
        db,
        "draft.promoted",
        request=request,
        actor_user_id=user.user_id,
        target_type="plugin_version",
        target_id=f"{slug}/{plugin_name}@{version}",
        meta={"skills": names, "new_plugin": creating},
    )
    return back(f"/catalogs/{slug}/{plugin_name}", "drafts-promoted")
