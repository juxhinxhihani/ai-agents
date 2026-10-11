import uuid

import pytest

from agent_hub.auth.principal import ALL_SCOPES, Action, Principal, authorize


def make(
    kind: str = "web",
    *,
    admin: bool = False,
    active: bool = True,
    grants: dict[str, str] | None = None,
    scopes: tuple[str, ...] = ALL_SCOPES,
    token_catalogs: frozenset[str] | None = None,
    fresh: bool = True,
) -> Principal:
    return Principal(
        kind=kind,  # type: ignore[arg-type]
        user_id=uuid.uuid4(),
        login="u",
        is_admin=admin,
        is_active=active,
        grants=grants if grants is not None else {"standards": "reader"},
        scopes=frozenset(scopes),
        token_catalogs=token_catalogs,
        session_fresh=fresh,
    )


CLIENT = {"standards": "reader", "client-acme": "publisher"}


@pytest.mark.parametrize(
    ("principal", "action", "catalog", "status"),
    [
        (None, Action.CATALOG_READ, "standards", 401),
        (make(active=False), Action.CATALOG_READ, "standards", 401),
        (make(), Action.CATALOG_READ, "standards", 200),
        (make(), Action.CATALOG_READ, "client-acme", 404),  # hidden, never 403
        (make(), Action.CATALOG_READ, None, 404),
        (make(grants=CLIENT), Action.CATALOG_READ, "client-acme", 200),
        (make(grants=CLIENT), Action.PUBLISH, "client-acme", 200),
        (make(grants=CLIENT), Action.PUBLISH, "standards", 403),  # visible, so 403 is fine
        (make(grants=CLIENT), Action.CATALOG_ADMIN, "client-acme", 403),
        (make(grants={"client-acme": "admin"}), Action.CATALOG_ADMIN, "client-acme", 200),
        (make("oauth", scopes=("mcp",)), Action.CATALOG_READ, "standards", 403),
        (make("oauth", scopes=("catalog:read",)), Action.CATALOG_READ, "standards", 200),
        (make("oauth", scopes=("catalog:read",)), Action.SKILLS_READ, "standards", 403),
        (make("oauth", scopes=("mcp",)), Action.MCP_USE, None, 200),
        (make("oauth", scopes=("catalog:read",)), Action.MCP_USE, None, 403),
        (make(), Action.DRAFTS, None, 200),  # any active user has an inbox
        (make("oauth", scopes=("mcp", "skills:draft")), Action.DRAFTS, None, 200),
        (make("oauth", scopes=("mcp",)), Action.DRAFTS, None, 403),
        (make(active=False), Action.DRAFTS, None, 401),
        (
            make("pat", grants=CLIENT, scopes=("catalog:read",), token_catalogs=frozenset({"standards"})),
            Action.CATALOG_READ,
            "client-acme",
            404,
        ),
        (
            make("pat", grants=CLIENT, scopes=("catalog:read",), token_catalogs=frozenset({"standards"})),
            Action.CATALOG_READ,
            "standards",
            200,
        ),
        (make("pat", grants=CLIENT, scopes=("catalog:read",)), Action.PUBLISH, "client-acme", 403),
        (make("pat", grants=CLIENT, scopes=("catalog:publish",)), Action.PUBLISH, "client-acme", 200),
        (make(), Action.ADMIN, None, 404),
        (make(admin=True), Action.ADMIN, None, 200),
        (make(admin=True, fresh=False), Action.ADMIN, None, 401),
        (make("pat", admin=True, scopes=("catalog:read",)), Action.ADMIN, None, 403),
        (make("pat", admin=True, scopes=("admin",)), Action.ADMIN, None, 200),
    ],
)
def test_authorize_matrix(principal: Principal | None, action: Action, catalog: str | None, status: int) -> None:
    decision = authorize(principal, action, catalog)
    assert (200 if decision.allowed else decision.status) == status


def test_insufficient_scope_reports_required_scope() -> None:
    decision = authorize(make("oauth", scopes=("mcp",)), Action.SKILLS_READ, "standards")
    assert decision.required_scope == "skills:read"


def test_readable_catalogs_respects_token_restriction() -> None:
    p = make("pat", grants=CLIENT, token_catalogs=frozenset({"client-acme"}))
    assert p.readable_catalogs() == ["client-acme"]
    assert make(grants=CLIENT).readable_catalogs() == ["client-acme", "standards"]
