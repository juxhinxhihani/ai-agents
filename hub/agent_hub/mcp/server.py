"""MCP server at /mcp (Streamable HTTP, stateless, OAuth protected).

Reads are filtered by grants. The only writes are skill drafts in the caller's own inbox (scope skills:draft):
nothing reaches a plugin until the user reviews and promotes it in the web UI.
"""

import contextvars
import json
import random
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import mcp.types as t
from fastapi import FastAPI, HTTPException
from mcp.server import Server, ServerRequestContext
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import Receive, Scope, Send

from agent_hub import __version__
from agent_hub.auth.principal import SCOPE_DRAFTS, SCOPE_MCP, Action, Principal, authorize
from agent_hub.auth.resource import authenticate, require
from agent_hub.catalogs import drafts, service, usage
from agent_hub.catalogs.service import CurrentPlugin
from agent_hub.catalogs.storage import Storage
from agent_hub.catalogs.zipcheck import parse_frontmatter
from agent_hub.config import Settings
from agent_hub.db.models import Catalog, PluginItem
from agent_hub.security import audit, ratelimit

current_principal: contextvars.ContextVar[Principal | None] = contextvars.ContextVar("mcp_principal", default=None)

AUDIT_SAMPLE = 0.1
RATE_LIMIT = (120, 60)
DRAFT_RATE_LIMIT = (60, 3600)
CHALLENGE_SCOPE = f"{SCOPE_MCP} {SCOPE_DRAFTS}"
PRECEDENCE = (
    "Precedence (highest first): the repository's CLAUDE.md / AGENTS.md, then the client plugin, "
    "then stack plugins, then core. When rules conflict, follow the higher one."
)
INSTRUCTIONS = (
    "Agent Hub serves your team's skills, agents, commands and coding standards. "
    "Call get_instructions first in a new task, then list_skills / search to find relevant skills "
    "and get_skill to load one before following it. When the user wants to keep a workflow, prompt or "
    "checklist for later, call save_skill: it goes to their Agent Hub inbox for review, not straight to the team."
)

READ_ONLY = t.ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
SAVES_DRAFT = t.ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)


def _schema(props: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False}


S = {"type": "string"}
CATALOG = {
    "type": "string",
    "description": "Catalog slug (e.g. standards, client-acme). Optional when the name is unique.",
}

TOOLS = [
    t.Tool(
        name="list_catalogs",
        description="List the catalogs you can read (standards and your client catalogs).",
        input_schema=_schema({}, []),
        annotations=READ_ONLY,
    ),
    t.Tool(
        name="list_plugins",
        description="List the plugins in a catalog with their current versions.",
        input_schema=_schema({"catalog": S}, ["catalog"]),
        annotations=READ_ONLY,
    ),
    t.Tool(
        name="list_skills",
        description="List skills (name and when to use them), optionally filtered by catalog and plugin.",
        input_schema=_schema({"catalog": CATALOG, "plugin": S}, []),
        annotations=READ_ONLY,
    ),
    t.Tool(
        name="get_skill",
        description="Get a skill's SKILL.md (with frontmatter) and the list of its extra files.",
        input_schema=_schema({"plugin": S, "skill": S, "catalog": CATALOG}, ["plugin", "skill"]),
        annotations=READ_ONLY,
    ),
    t.Tool(
        name="get_skill_file",
        description="Get one extra file of a skill (e.g. references/detail.md). Text only, max 512 KB.",
        input_schema=_schema({"plugin": S, "skill": S, "path": S, "catalog": CATALOG}, ["plugin", "skill", "path"]),
        annotations=READ_ONLY,
    ),
    t.Tool(
        name="get_instructions",
        description="Get the merged global instructions: core principles, git rules, stack and client rules, and precedence.",
        input_schema=_schema({"catalog": CATALOG}, []),
        annotations=READ_ONLY,
    ),
    t.Tool(
        name="get_agent",
        description="Get a subagent definition (markdown with frontmatter) from a plugin.",
        input_schema=_schema({"plugin": S, "agent": S, "catalog": CATALOG}, ["plugin", "agent"]),
        annotations=READ_ONLY,
    ),
    t.Tool(
        name="get_command",
        description="Get a slash command definition (markdown with frontmatter) from a plugin.",
        input_schema=_schema({"plugin": S, "command": S, "catalog": CATALOG}, ["plugin", "command"]),
        annotations=READ_ONLY,
    ),
    t.Tool(
        name="search",
        description="Search skills, agents and commands. Returns ids for the fetch tool.",
        input_schema=_schema({"query": {"type": "string", "description": "Search terms"}}, ["query"]),
        output_schema={
            "type": "object",
            "properties": {
                "results": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"id": S, "title": S, "url": S},
                        "required": ["id", "title", "url"],
                    },
                }
            },
            "required": ["results"],
        },
        annotations=READ_ONLY,
    ),
    t.Tool(
        name="fetch",
        description="Fetch the full text of a search result by id (e.g. skill:standards/core/git-branch-commit-conventions).",
        input_schema=_schema({"id": {"type": "string", "description": "Id returned by search"}}, ["id"]),
        output_schema={
            "type": "object",
            "properties": {"id": S, "title": S, "text": S, "url": S, "metadata": {"type": "object"}},
            "required": ["id", "title", "text", "url"],
        },
        annotations=READ_ONLY,
    ),
]
DRAFT_TOOLS = [
    t.Tool(
        name="save_skill",
        description=(
            "Save a reusable skill (instructions an agent can follow later) as a draft in the user's Agent Hub inbox. "
            "Use when the user asks to save, keep or remember a workflow, prompt, checklist or how-to as a skill. "
            "Saving the same name again replaces the draft. Nothing is published until the user reviews it in the "
            "hub; tell them the review link."
        ),
        input_schema=_schema(
            {
                "name": {"type": "string", "description": "Lowercase kebab-case name, e.g. weekly-status-report"},
                "description": {
                    "type": "string",
                    "description": "When to use the skill, as one or two sentences an agent can match a task against",
                },
                "instructions": {
                    "type": "string",
                    "description": "Markdown body of SKILL.md: goal, steps, rules and a short example",
                },
                "files": {
                    "type": "object",
                    "additionalProperties": {"type": "string"},
                    "description": 'Optional extra text files by relative path, e.g. {"references/checklist.md": "..."}',
                },
                "note": {"type": "string", "description": "Optional note for the review: where this came from, why"},
            },
            ["name", "description", "instructions"],
        ),
        annotations=SAVES_DRAFT,
    ),
    t.Tool(
        name="list_drafts",
        description="List the skill drafts waiting in the user's Agent Hub inbox, with review links.",
        input_schema=_schema({}, []),
        annotations=READ_ONLY,
    ),
]


class ToolError(Exception):
    pass


@dataclass
class Ctx:
    db: AsyncSession
    principal: Principal
    storage: Storage
    settings: Settings
    sessionmaker: async_sessionmaker[AsyncSession]

    async def current(self, catalog: str | None) -> list[CurrentPlugin]:
        readable = self.principal.readable_catalogs()
        if catalog is not None:
            if catalog not in readable:
                raise ToolError(f"catalog not found: {catalog}")
            readable = [catalog]
        ordered = sorted(readable, key=lambda c: (c != "standards", not c.startswith("client-"), c))
        return await service.current_plugins(self.db, ordered)

    async def plugin(self, name: str, catalog: str | None) -> CurrentPlugin:
        matches = [c for c in await self.current(catalog) if c.plugin.name == name]
        if not matches:
            raise ToolError(f"plugin not found: {name}")
        if len(matches) > 1:
            raise ToolError(
                f"plugin {name} exists in several catalogs ({', '.join(m.catalog.slug for m in matches)}); pass catalog"
            )
        return matches[0]

    async def item(self, plugin: str, kind: str, name: str, catalog: str | None) -> tuple[CurrentPlugin, PluginItem]:
        cur = await self.plugin(plugin, catalog)
        for item in await service.items_for(self.db, [cur.version.id], kind):
            if item.name == name:
                return cur, item
        raise ToolError(f"{kind} not found: {plugin}/{name}")

    def inbox_url(self, draft: Any) -> str:
        return f"{self.settings.base_url}/inbox/{draft.id}"

    def url(self, catalog: str, plugin: str, kind: str = "", name: str = "") -> str:
        anchor = f"#{kind}-{name}" if kind else ""
        return f"{self.settings.base_url}/catalogs/{catalog}/{plugin}{anchor}"


def _json(data: Any) -> t.CallToolResult:
    """Structured result plus the same object as JSON text (required by ChatGPT connectors)."""
    payload = data if isinstance(data, dict) else {"items": data}
    return t.CallToolResult(
        content=[t.TextContent(type="text", text=json.dumps(payload, indent=2))], structured_content=payload
    )


def _text(value: str) -> t.CallToolResult:
    return t.CallToolResult(content=[t.TextContent(type="text", text=value)])


async def tool_list_catalogs(c: Ctx, _: dict[str, Any]) -> t.CallToolResult:
    rows = (
        await c.db.scalars(
            select(Catalog).where(Catalog.slug.in_(c.principal.readable_catalogs())).order_by(Catalog.slug)
        )
    ).all()
    return _json(
        [
            {"slug": r.slug, "kind": r.kind, "display_name": r.display_name, "role": c.principal.grants[r.slug]}
            for r in rows
        ]
    )


async def tool_list_plugins(c: Ctx, a: dict[str, Any]) -> t.CallToolResult:
    return _json(
        [
            {"name": p.plugin.name, "description": p.plugin.description, "version": p.version.version}
            for p in await c.current(a["catalog"])
        ]
    )


async def tool_list_skills(c: Ctx, a: dict[str, Any]) -> t.CallToolResult:
    current = [p for p in await c.current(a.get("catalog")) if not a.get("plugin") or p.plugin.name == a["plugin"]]
    by_id = {p.version.id: p for p in current}
    items = await service.items_for(c.db, list(by_id), "skill")
    return _json(
        [
            {
                "id": f"skill:{by_id[i.plugin_version_id].catalog.slug}/{by_id[i.plugin_version_id].plugin.name}/{i.name}",
                "catalog": by_id[i.plugin_version_id].catalog.slug,
                "plugin": by_id[i.plugin_version_id].plugin.name,
                "name": i.name,
                "description": i.description,
            }
            for i in items
        ]
    )


async def tool_get_skill(c: Ctx, a: dict[str, Any]) -> t.CallToolResult:
    cur, item = await c.item(a["plugin"], "skill", a["skill"], a.get("catalog"))
    folder = item.path.rsplit("/", 1)[0]
    content = service.read_text(c.storage, cur.version, item.path) or ""
    files = [p[len(folder) + 1 :] for p in service.list_files(c.storage, cur.version, folder) if p != item.path]
    footer = f"\n\n---\nExtra files (load with get_skill_file): {', '.join(files)}" if files else ""
    await usage.record(c.sessionmaker, cur.catalog.slug, cur.plugin.name, "skill", item.name, "mcp")
    return _text(content + footer)


async def tool_get_skill_file(c: Ctx, a: dict[str, Any]) -> t.CallToolResult:
    cur, item = await c.item(a["plugin"], "skill", a["skill"], a.get("catalog"))
    rel = str(a["path"]).strip("/")
    if not rel or ".." in rel.split("/") or "\\" in rel:
        raise ToolError("invalid path")
    folder = item.path.rsplit("/", 1)[0]
    content = service.read_text(c.storage, cur.version, f"{folder}/{rel}")
    if content is None:
        raise ToolError(f"file not found or not text (max 512 KB): {rel}")
    return _text(content)


async def tool_get_instructions(c: Ctx, a: dict[str, Any]) -> t.CallToolResult:
    catalog = a.get("catalog")
    catalogs = ["standards"] + ([catalog] if catalog and catalog != "standards" else [])
    current = [p for p in await c.current(None) if p.catalog.slug in catalogs]
    by_id = {p.version.id: p for p in current}
    items = await service.items_for(c.db, list(by_id), "instructions")
    order = {"core": 0}
    items.sort(
        key=lambda i: (
            by_id[i.plugin_version_id].catalog.slug != "standards",
            order.get(by_id[i.plugin_version_id].plugin.name, 1),
            by_id[i.plugin_version_id].plugin.name,
        )
    )
    parts = [f"# Agent Hub instructions\n\n{PRECEDENCE}"]
    for i in items:
        cur = by_id[i.plugin_version_id]
        parts.append(f"## From {cur.catalog.slug}/{cur.plugin.name} {cur.version.version}\n\n{i.body.strip()}")
    return _text("\n\n".join(parts))


async def _get_kind(c: Ctx, a: dict[str, Any], kind: str, key: str) -> t.CallToolResult:
    cur, item = await c.item(a["plugin"], kind, a[key], a.get("catalog"))
    await usage.record(c.sessionmaker, cur.catalog.slug, cur.plugin.name, kind, item.name, "mcp")
    return _text(service.read_text(c.storage, cur.version, item.path) or item.body)


async def tool_get_agent(c: Ctx, a: dict[str, Any]) -> t.CallToolResult:
    return await _get_kind(c, a, "agent", "agent")


async def tool_get_command(c: Ctx, a: dict[str, Any]) -> t.CallToolResult:
    return await _get_kind(c, a, "command", "command")


async def tool_search(c: Ctx, a: dict[str, Any]) -> t.CallToolResult:
    query = str(a.get("query", "")).strip()[:200]
    current = await c.current(None)
    by_id = {p.version.id: p for p in current}
    results: list[dict[str, str]] = []
    if query and by_id:
        tsq = func.websearch_to_tsquery("english", query)
        stmt = (
            select(PluginItem)
            .where(PluginItem.plugin_version_id.in_(list(by_id)), PluginItem.kind.in_(["skill", "agent", "command"]))
            .where(or_(PluginItem.tsv.bool_op("@@")(tsq), PluginItem.name.ilike(f"%{query}%")))
            .order_by(func.ts_rank(PluginItem.tsv, tsq).desc(), PluginItem.name)
            .limit(20)
        )
        for i in (await c.db.scalars(stmt)).all():
            cur = by_id[i.plugin_version_id]
            results.append(
                {
                    "id": f"{i.kind}:{cur.catalog.slug}/{cur.plugin.name}/{i.name}",
                    "title": f"{i.name} ({i.kind}, {cur.plugin.name}){': ' + i.description if i.description else ''}"[
                        :300
                    ],
                    "url": c.url(cur.catalog.slug, cur.plugin.name, i.kind, i.name),
                }
            )
    return _json({"results": results})


async def tool_save_skill(c: Ctx, a: dict[str, Any]) -> t.CallToolResult:
    files = a.get("files")
    if files is not None and not isinstance(files, dict):
        raise ToolError("files must be an object of relative path -> text")
    note = a.get("note") if isinstance(a.get("note"), str) else None
    if not await ratelimit.hit(c.db, f"draft:{c.principal.user_id}", *DRAFT_RATE_LIMIT):
        raise ToolError("draft limit reached (60 per hour); try again later")
    try:
        skill = drafts.from_text(a["name"], a["description"], a["instructions"], files)
        saved = await drafts.save(
            c.db, c.principal.user_id, skill, source="mcp", client_id=c.principal.client_id, note=note
        )
    except drafts.DraftError as exc:
        await c.db.rollback()
        raise ToolError(str(exc)) from exc
    review_url = c.inbox_url(saved.draft)
    await audit.record(
        c.db,
        "draft.saved",
        actor_user_id=c.principal.user_id,
        actor_client_id=c.principal.client_id,
        target_type="skill_draft",
        target_id=skill.name,
        meta={"via": "mcp", "status": saved.status, "files": len(skill.files)},
    )
    verb = {"created": "Saved", "updated": "Updated", "unchanged": "Already saved (no changes)"}[saved.status]
    return _json(
        {
            "name": skill.name,
            "status": saved.status,
            "files": sorted(skill.files),
            "review_url": review_url,
            "message": f"{verb} in your Agent Hub inbox. Nothing is published until you review it: {review_url}",
        }
    )


async def tool_list_drafts(c: Ctx, _: dict[str, Any]) -> t.CallToolResult:
    rows = await drafts.list_for(c.db, c.principal.user_id)
    return _json(
        {
            "inbox_url": f"{c.settings.base_url}/inbox",
            "drafts": [
                {
                    "name": d.name,
                    "description": d.description,
                    "updated_at": d.updated_at.isoformat(timespec="seconds"),
                    "review_url": c.inbox_url(d),
                }
                for d in rows
            ],
        }
    )


async def tool_fetch(c: Ctx, a: dict[str, Any]) -> t.CallToolResult:
    ident = str(a.get("id", ""))
    kind, _, rest = ident.partition(":")
    parts = rest.split("/")
    if kind not in ("skill", "agent", "command") or len(parts) != 3:
        raise ToolError("unknown id")
    catalog, plugin, name = parts
    cur, item = await c.item(plugin, kind, name, catalog)
    body = service.read_text(c.storage, cur.version, item.path) or item.body
    return _json(
        {
            "id": ident,
            "title": f"{name} ({kind}, {plugin})",
            "text": body,
            "url": c.url(catalog, plugin, kind, name),
            "metadata": {
                "catalog": catalog,
                "plugin": plugin,
                "version": cur.version.version,
                "kind": kind,
                "description": item.description or "",
            },
        }
    )


HANDLERS: dict[str, Callable[[Ctx, dict[str, Any]], Awaitable[t.CallToolResult]]] = {
    "list_catalogs": tool_list_catalogs,
    "list_plugins": tool_list_plugins,
    "list_skills": tool_list_skills,
    "get_skill": tool_get_skill,
    "get_skill_file": tool_get_skill_file,
    "get_instructions": tool_get_instructions,
    "get_agent": tool_get_agent,
    "get_command": tool_get_command,
    "search": tool_search,
    "fetch": tool_fetch,
    "save_skill": tool_save_skill,
    "list_drafts": tool_list_drafts,
}
REQUIRED = {tool.name: tool.input_schema.get("required", []) for tool in [*TOOLS, *DRAFT_TOOLS]}
DRAFT_TOOL_NAMES = {tool.name for tool in DRAFT_TOOLS}


def can_draft(principal: Principal | None) -> bool:
    return authorize(principal, Action.DRAFTS).allowed


def build_server(app: FastAPI) -> Server[Any]:
    @asynccontextmanager
    async def ctx() -> AsyncIterator[Ctx]:
        principal = current_principal.get()
        if principal is None:  # the ASGI wrapper always sets it; defensive
            raise ToolError("not authenticated")
        sessionmaker: async_sessionmaker[AsyncSession] = app.state.sessionmaker
        async with sessionmaker() as db:
            yield Ctx(db, principal, app.state.storage, app.state.settings, sessionmaker)

    async def list_tools(_: ServerRequestContext[Any], __: t.PaginatedRequestParams | None) -> t.ListToolsResult:
        return t.ListToolsResult(tools=TOOLS + DRAFT_TOOLS if can_draft(current_principal.get()) else TOOLS)

    async def call_tool(_: ServerRequestContext[Any], params: t.CallToolRequestParams) -> t.CallToolResult:
        handler = HANDLERS.get(params.name)
        args = dict(params.arguments or {})
        if handler is None:
            return t.CallToolResult(
                content=[t.TextContent(type="text", text=f"unknown tool: {params.name}")], is_error=True
            )
        if params.name in DRAFT_TOOL_NAMES and not can_draft(current_principal.get()):
            text = "this connection may not save drafts: reconnect Agent Hub and approve 'Save skill drafts'"
            return t.CallToolResult(content=[t.TextContent(type="text", text=text)], is_error=True)
        missing = [k for k in REQUIRED[params.name] if not isinstance(args.get(k), str) or not args[k]]
        if missing:
            return t.CallToolResult(
                content=[t.TextContent(type="text", text=f"missing argument(s): {', '.join(missing)}")], is_error=True
            )
        async with ctx() as c:
            try:
                result = await handler(c, args)
                error = None
            except ToolError as exc:
                result = t.CallToolResult(content=[t.TextContent(type="text", text=str(exc))], is_error=True)
                error = str(exc)
            if error or random.random() < AUDIT_SAMPLE:  # noqa: S311  # nosec B311
                await audit.record(
                    c.db,
                    "mcp.tool_call",
                    actor_user_id=c.principal.user_id,
                    actor_client_id=c.principal.client_id,
                    target_type="tool",
                    target_id=params.name,
                    meta={"error": error, "args": {k: str(v)[:100] for k, v in args.items()}},
                )
            return result

    async def list_resources(
        _: ServerRequestContext[Any], __: t.PaginatedRequestParams | None
    ) -> t.ListResourcesResult:
        async with ctx() as c:
            current = await c.current(None)
            by_id = {p.version.id: p for p in current}
            items = await service.items_for(c.db, list(by_id), "skill")
            return t.ListResourcesResult(
                resources=[
                    t.Resource(
                        name=f"{by_id[i.plugin_version_id].plugin.name}/{i.name}",
                        uri=f"agenthub://{by_id[i.plugin_version_id].catalog.slug}/{by_id[i.plugin_version_id].plugin.name}/skills/{i.name}/SKILL.md",
                        description=i.description,
                        mime_type="text/markdown",
                    )
                    for i in items
                ]
            )

    async def read_resource(_: ServerRequestContext[Any], params: t.ReadResourceRequestParams) -> t.ReadResourceResult:
        uri = str(params.uri)
        parts = uri.removeprefix("agenthub://").split("/")
        if not uri.startswith("agenthub://") or len(parts) != 5 or parts[2] != "skills" or parts[4] != "SKILL.md":
            raise ValueError(f"Unknown resource: {uri}")
        async with ctx() as c:
            try:
                cur, item = await c.item(parts[1], "skill", parts[3], parts[0])
            except ToolError as exc:
                raise ValueError(f"Unknown resource: {uri}") from exc
            body = service.read_text(c.storage, cur.version, item.path) or ""
            return t.ReadResourceResult(
                contents=[t.TextResourceContents(uri=uri, mime_type="text/markdown", text=body)]
            )

    async def list_prompts(_: ServerRequestContext[Any], __: t.PaginatedRequestParams | None) -> t.ListPromptsResult:
        async with ctx() as c:
            current = await c.current(None)
            by_id = {p.version.id: p for p in current}
            items = await service.items_for(c.db, list(by_id), "command")
            return t.ListPromptsResult(
                prompts=[
                    t.Prompt(
                        name=f"{by_id[i.plugin_version_id].plugin.name}:{i.name}",
                        description=i.description,
                        arguments=[
                            t.PromptArgument(name="arguments", description="Text passed as $ARGUMENTS", required=False)
                        ],
                    )
                    for i in items
                ]
            )

    async def get_prompt(_: ServerRequestContext[Any], params: t.GetPromptRequestParams) -> t.GetPromptResult:
        plugin, _sep, command = params.name.partition(":")
        async with ctx() as c:
            try:
                cur, item = await c.item(plugin, "command", command, None)
            except ToolError as exc:
                raise ValueError(f"Unknown prompt: {params.name}") from exc
            _meta, body = parse_frontmatter(service.read_text(c.storage, cur.version, item.path) or item.body)
            arguments = (params.arguments or {}).get("arguments", "")
            return t.GetPromptResult(
                description=item.description,
                messages=[
                    t.PromptMessage(
                        role="user",
                        content=t.TextContent(type="text", text=body.replace("$ARGUMENTS", arguments).strip()),
                    )
                ],
            )

    return Server(
        "agent-hub",
        version=__version__,
        title="Agent Hub",
        instructions=INSTRUCTIONS,
        on_list_tools=list_tools,
        on_call_tool=call_tool,
        on_list_resources=list_resources,
        on_read_resource=read_resource,
        on_list_prompts=list_prompts,
        on_get_prompt=get_prompt,
    )


class McpEndpoint:
    """ASGI app for /mcp: authenticates, rate limits, then hands over to the stateless MCP transport."""

    def __init__(self, app: FastAPI) -> None:
        self.app = app
        self.server = build_server(app)

    def _new_session_manager(self) -> None:
        """A session manager runs once; each app lifespan gets a fresh one."""
        settings: Settings = self.app.state.settings
        hosts = [settings.base_url.split("://", 1)[1]]
        self.server.streamable_http_app(
            stateless_http=True,
            json_response=True,
            transport_security=TransportSecuritySettings(
                enable_dns_rebinding_protection=True,
                allowed_hosts=[*hosts, "localhost:*", "127.0.0.1:*"],
                allowed_origins=["*"],
            ),
        )

    @asynccontextmanager
    async def lifespan(self, _: FastAPI) -> AsyncIterator[None]:
        self._new_session_manager()
        async with self.server.session_manager.run():
            yield

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        request = Request(scope, receive)
        settings: Settings = self.app.state.settings
        async with self.app.state.sessionmaker() as db:
            try:
                principal = await authenticate(
                    request, db, settings, mcp=True, allow_session=False, challenge_scope=CHALLENGE_SCOPE
                )
                require(principal, settings, Action.MCP_USE, mcp=True)
            except HTTPException as exc:
                await JSONResponse({"error": exc.detail}, status_code=exc.status_code, headers=exc.headers)(
                    scope, receive, send
                )
                return
            key = f"mcp:{principal.token_id or principal.user_id}"
            if not await ratelimit.hit(db, key, *RATE_LIMIT):
                await JSONResponse({"error": "rate limit exceeded"}, status_code=429, headers={"Retry-After": "60"})(
                    scope, receive, send
                )
                return
        token = current_principal.set(principal)
        try:
            await self.server.session_manager.handle_request(scope, receive, send)
        finally:
            current_principal.reset(token)
