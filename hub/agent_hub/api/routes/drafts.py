"""JSON API for the skill inbox: the CLI saves drafts here (`agent-hub save`, `agent-hub import`)."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from agent_hub.auth.principal import SCOPE_DRAFTS, Action
from agent_hub.auth.resource import authenticate, require
from agent_hub.catalogs import drafts, skill_lint, skill_upload
from agent_hub.catalogs.zipcheck import ArchiveError
from agent_hub.db.models import SkillDraft
from agent_hub.security import audit, ratelimit
from agent_hub.web.deps import DB, SettingsDep

router = APIRouter(prefix="/api", tags=["api"])

API_RATE_LIMIT = (300, 3600)  # bulk imports upload one request per skill


class DraftOut(BaseModel):
    id: str
    name: str
    description: str
    sha256: str
    files: int
    source: str
    updated_at: datetime
    review_url: str


class FindingOut(BaseModel):
    severity: str
    rule: str
    message: str
    path: str
    line: int | None


class SavedOut(DraftOut):
    status: str
    findings: list[FindingOut] = []


def _out(draft: SkillDraft, base_url: str) -> DraftOut:
    return DraftOut(
        id=str(draft.id),
        name=draft.name,
        description=draft.description,
        sha256=draft.sha256,
        files=draft.file_count,
        source=draft.source,
        updated_at=draft.updated_at,
        review_url=f"{base_url}/inbox/{draft.id}",
    )


@router.get("/drafts", response_model=list[DraftOut])
async def list_drafts(request: Request, db: DB, settings: SettingsDep) -> list[DraftOut]:
    p = await authenticate(request, db, settings, challenge_scope=SCOPE_DRAFTS)
    require(p, settings, Action.DRAFTS)
    return [_out(d, settings.base_url) for d in await drafts.list_for(db, p.user_id)]


@router.post("/drafts", response_model=SavedOut)
async def save_draft(
    request: Request,
    db: DB,
    settings: SettingsDep,
    file: Annotated[UploadFile, File(description=".skill file: a zip with one folder holding SKILL.md")],
    note: Annotated[str, Form(max_length=drafts.MAX_NOTE)] = "",
) -> SavedOut:
    p = await authenticate(request, db, settings, allow_session=False, challenge_scope=SCOPE_DRAFTS)
    require(p, settings, Action.DRAFTS)
    if not await ratelimit.hit(db, f"draft-api:{p.user_id}", *API_RATE_LIMIT):
        raise HTTPException(429, "draft rate limit reached (300 per hour)")
    try:
        skill = skill_upload.read_skill(await file.read(skill_upload.MAX_SKILL_BYTES + 1))
        saved = await drafts.save(db, p.user_id, skill, source="api", client_id=p.client_id, note=note)
    except (ArchiveError, drafts.DraftError) as exc:
        await db.rollback()
        raise HTTPException(422, str(exc)) from exc
    out = _out(saved.draft, settings.base_url)
    await audit.record(
        db,
        "draft.saved",
        request=request,
        actor_user_id=p.user_id,
        actor_client_id=p.client_id,
        target_type="skill_draft",
        target_id=skill.name,
        meta={"via": "api", "status": saved.status, "files": len(skill.files)},
    )
    findings = [FindingOut(**vars(f)) for f in skill_lint.lint(skill)]
    return SavedOut(**out.model_dump(), status=saved.status, findings=findings)
