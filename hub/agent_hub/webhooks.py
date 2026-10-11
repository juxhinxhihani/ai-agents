"""Outgoing webhooks: tell other systems (Slack, CI, chat bots) when plugins are published, changed or yanked.

Each delivery is a JSON POST with an `X-AgentHub-Signature: sha256=<hmac>` header (HMAC-SHA256 of the raw body with the
webhook secret) and a `text` field, so Slack-style incoming webhooks work too. Targets must be public https URLs.
"""

import asyncio
import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

import httpx2
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from agent_hub.auth.clients import ClientError, _assert_public_host
from agent_hub.db.models import Webhook
from agent_hub.logging import get_logger
from agent_hub.security.crypto import TokenCipher

log = get_logger(__name__)

EVENTS = {
    "plugin.published": "Plugin version published",
    "plugin.skill_added": "Skill added to a plugin",
    "draft.promoted": "Inbox drafts added to a plugin",
    "plugin.yanked": "Plugin version yanked",
}
TEST_EVENT = "webhook.test"
MAX_URL = 500
TIMEOUT = 5.0
_tasks: set[asyncio.Task[None]] = set()


class WebhookError(Exception):
    pass


def validate_url(url: str) -> str:
    url = url.strip()
    parts = urlsplit(url)
    if len(url) > MAX_URL or parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise WebhookError("Use a public https URL without a username or password.")
    return url


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def message(event: str, target: str, meta: dict[str, Any], base_url: str) -> dict[str, Any]:
    label = EVENTS.get(event, "Webhook test")
    detail = f" ({meta['reason']})" if event == "plugin.yanked" and meta.get("reason") else ""
    skills = f": {', '.join(meta['skills'])}" if meta.get("skills") else ""
    link = f"{base_url}/whats-new"
    return {
        "event": event,
        "text": f"Agent Hub: {label} - {target}{skills}{detail} {link}",
        "target": target,
        "meta": meta,
        "url": link,
        "sent_at": datetime.now(UTC).isoformat(),
    }


async def send_one(
    sessionmaker: async_sessionmaker[AsyncSession], cipher: TokenCipher, hook_id: uuid.UUID, payload: dict[str, Any]
) -> tuple[int | None, str]:
    """Deliver to one webhook and record the outcome. Never raises."""
    status: int | None = None
    error = ""
    try:
        async with sessionmaker() as db:
            hook = await db.get(Webhook, hook_id)
            if hook is None:
                return None, "deleted"
            url, secret = hook.url, cipher.decrypt(hook.secret_enc) or ""
        validate_url(url)
        try:
            await _assert_public_host(urlsplit(url).hostname or "")
        except ClientError as exc:
            raise WebhookError("target host does not resolve or is not public") from exc
        body = json.dumps(payload, separators=(",", ":")).encode()
        async with httpx2.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as http:
            resp = await http.post(
                url,
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "agent-hub-webhook",
                    "X-AgentHub-Event": str(payload["event"]),
                    "X-AgentHub-Signature": sign(secret, body),
                },
            )
        status = resp.status_code
        if status >= 300:
            error = f"HTTP {status}"
    except WebhookError as exc:
        error = str(exc)[:250]
    except httpx2.HTTPError as exc:
        error = f"{type(exc).__name__}"
    except Exception as exc:  # noqa: BLE001 - one broken target must not affect others or the request
        error = f"{type(exc).__name__}"
        log.warning("webhook.failed", error=error)
    try:
        async with sessionmaker() as db:
            hook = await db.get(Webhook, hook_id)
            if hook is not None:
                hook.last_at, hook.last_status, hook.last_error = datetime.now(UTC), status, error[:300]
                await db.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("webhook.record_failed", error=type(exc).__name__)
    return status, error


async def deliver(
    sessionmaker: async_sessionmaker[AsyncSession],
    cipher: TokenCipher,
    base_url: str,
    event: str,
    target: str,
    meta: dict[str, Any],
) -> None:
    async with sessionmaker() as db:
        hooks = (await db.scalars(select(Webhook).where(Webhook.enabled.is_(True)))).all()
        ids = [h.id for h in hooks if event in h.events]
    payload = message(event, target, meta, base_url)
    await asyncio.gather(*(send_one(sessionmaker, cipher, i, payload) for i in ids))


def fire(app: Any, event: str, target: str, meta: dict[str, Any]) -> None:
    """Schedule deliveries without delaying the request. Safe to call from anywhere with the FastAPI app."""
    if event not in EVENTS:
        return
    task = asyncio.create_task(
        deliver(app.state.sessionmaker, app.state.token_cipher, app.state.settings.base_url, event, target, meta)
    )
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
