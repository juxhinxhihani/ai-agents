"""Audit trail writer."""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import Request

from agent_hub import webhooks
from agent_hub.db.models import AuditEvent
from agent_hub.logging import get_logger

log = get_logger("agent_hub.audit")


def client_ip(request: Request | None) -> str | None:
    if request is None or request.client is None:
        return None
    return request.client.host


async def record(
    session: AsyncSession,
    action: str,
    *,
    request: Request | None = None,
    actor_user_id: uuid.UUID | None = None,
    actor_client_id: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    meta: dict[str, Any] | None = None,
    commit: bool = True,
) -> None:
    session.add(
        AuditEvent(
            actor_user_id=actor_user_id,
            actor_client_id=actor_client_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            ip=client_ip(request),
            user_agent=(request.headers.get("user-agent", "")[:300] if request else None),
            meta_json=meta or {},
        )
    )
    if commit:
        await session.commit()
        if request is not None and action in webhooks.EVENTS:
            webhooks.fire(request.app, action, target_id or "", meta or {})
    log.info("audit", action=action, target_type=target_type, target_id=target_id, actor=str(actor_user_id or ""))
