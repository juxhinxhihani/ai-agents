"""Admin page for outgoing webhooks."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select

from agent_hub import webhooks
from agent_hub.db.models import Webhook
from agent_hub.security import audit
from agent_hub.security.crypto import new_token
from agent_hub.web.deps import CSRF, DB, SettingsDep, WebAdmin, render
from agent_hub.web.routes.pages import MESSAGES, back

router = APIRouter(tags=["web"], include_in_schema=False)
MESSAGES.update(
    {
        "webhook-deleted": ("success", "Webhook deleted."),
        "webhook-toggled": ("success", "Webhook updated."),
        "webhook-tested": ("success", "Test message sent. The result is shown in the Last delivery column."),
        "webhook-bad-url": ("danger", "Use a public https URL without a username or password."),
    }
)


async def _page(
    request: Request, db: DB, user: WebAdmin, settings: SettingsDep, created: tuple[str, str] | None = None
) -> Response:
    hooks = (await db.scalars(select(Webhook).order_by(Webhook.created_at))).all()
    message = MESSAGES.get(request.query_params.get("msg", ""))
    resp = render(
        request,
        "webhooks.html",
        {
            "hooks": hooks,
            "events": webhooks.EVENTS,
            "created": created,
            "message": message,
            "principal": user,
            "base": settings.base_url,
        },
    )
    if created:
        resp.headers["Cache-Control"] = "no-store"
    return resp


@router.get("/webhooks")
async def webhooks_page(request: Request, db: DB, user: WebAdmin, settings: SettingsDep) -> Response:
    return await _page(request, db, user, settings)


@router.post("/webhooks", dependencies=[CSRF])
async def create_webhook(
    request: Request,
    db: DB,
    user: WebAdmin,
    settings: SettingsDep,
    name: Annotated[str, Form()] = "",
    url: Annotated[str, Form()] = "",
) -> Response:
    form = await request.form()
    chosen = [e for e in form.getlist("events") if e in webhooks.EVENTS] or list(webhooks.EVENTS)
    try:
        clean = webhooks.validate_url(url)
    except webhooks.WebhookError:
        return back("/webhooks", "webhook-bad-url")
    if not name.strip():
        return back("/webhooks", "error-input")
    secret = "whsec_" + new_token()
    cipher = request.app.state.token_cipher
    hook = Webhook(
        name=name.strip()[:100],
        url=clean,
        secret_enc=cipher.encrypt(secret),
        events=[str(e) for e in chosen],
        created_by=user.user_id,
    )
    db.add(hook)
    await audit.record(
        db, "webhook.created", request=request, actor_user_id=user.user_id, target_type="webhook", target_id=hook.name
    )
    return await _page(request, db, user, settings, created=(hook.name, secret))


async def _hook_or_404(db: DB, hook_id: uuid.UUID) -> Webhook:
    hook = await db.get(Webhook, hook_id)
    if hook is None:
        raise HTTPException(404)
    return hook


@router.post("/webhooks/{hook_id}/delete", dependencies=[CSRF])
async def delete_webhook(hook_id: uuid.UUID, request: Request, db: DB, user: WebAdmin) -> Response:
    hook = await _hook_or_404(db, hook_id)
    name = hook.name
    await db.delete(hook)
    await audit.record(
        db, "webhook.deleted", request=request, actor_user_id=user.user_id, target_type="webhook", target_id=name
    )
    return back("/webhooks", "webhook-deleted")


@router.post("/webhooks/{hook_id}/toggle", dependencies=[CSRF])
async def toggle_webhook(hook_id: uuid.UUID, request: Request, db: DB, user: WebAdmin) -> Response:
    hook = await _hook_or_404(db, hook_id)
    hook.enabled = not hook.enabled
    await audit.record(
        db,
        "webhook.enabled" if hook.enabled else "webhook.disabled",
        request=request,
        actor_user_id=user.user_id,
        target_type="webhook",
        target_id=hook.name,
    )
    return back("/webhooks", "webhook-toggled")


@router.post("/webhooks/{hook_id}/test", dependencies=[CSRF])
async def test_webhook(hook_id: uuid.UUID, request: Request, db: DB, user: WebAdmin, settings: SettingsDep) -> Response:
    hook = await _hook_or_404(db, hook_id)
    payload = webhooks.message(webhooks.TEST_EVENT, f"test from {user.login}", {}, settings.base_url)
    await webhooks.send_one(request.app.state.sessionmaker, request.app.state.token_cipher, hook.id, payload)
    return back("/webhooks", "webhook-tested")
