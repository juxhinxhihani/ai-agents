"""In-memory fake of the GitHub OAuth + REST endpoints the hub uses (httpx MockTransport)."""

import json
import secrets
from dataclasses import dataclass, field
from urllib.parse import parse_qs

import httpx2


@dataclass
class FakeUser:
    id: int
    login: str
    name: str = "Test User"
    teams: list[str] = field(default_factory=list)
    org_member: bool = True


class FakeGitHub:
    def __init__(self, org: str = "") -> None:
        self.org = org
        self.users: dict[str, FakeUser] = {}
        self.codes: dict[str, str] = {}  # code -> login
        self.tokens: dict[str, str] = {}  # token -> login
        self.revoked: set[str] = set()
        self.verifiers: dict[str, str] = {}

    def add_user(self, login: str, **kw: object) -> FakeUser:
        user = FakeUser(id=1000 + len(self.users), login=login, **kw)  # type: ignore[arg-type]
        self.users[login] = user
        return user

    def issue_code(self, login: str) -> str:
        code = secrets.token_hex(8)
        self.codes[code] = login
        return code

    def revoke_tokens_of(self, login: str) -> None:
        self.revoked |= {t for t, user in self.tokens.items() if user == login}

    def transport(self) -> httpx2.MockTransport:
        return httpx2.MockTransport(self._handle)

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        path = request.url.path
        if path == "/login/oauth/access_token":
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            login = self.codes.pop(form.get("code", ""), None)
            if login is None or not form.get("code_verifier"):
                return httpx2.Response(200, json={"error": "bad_verification_code"})
            token = "gho_" + secrets.token_hex(12)
            self.tokens[token] = login
            return httpx2.Response(200, json={"access_token": token, "token_type": "bearer", "scope": "read:user"})
        token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        login = self.tokens.get(token)
        if login is None or token in self.revoked:
            return httpx2.Response(401, json={"message": "Bad credentials"})
        user = self.users[login]
        if path == "/user":
            return httpx2.Response(
                200,
                json={"id": user.id, "login": user.login, "name": user.name, "avatar_url": None},
                headers={"x-oauth-scopes": "read:user"},
            )
        if path == f"/user/memberships/orgs/{self.org}":
            if not user.org_member:
                return httpx2.Response(404, json={"message": "Not Found"})
            return httpx2.Response(200, json={"state": "active"})
        if path == "/user/teams":
            return httpx2.Response(
                200, content=json.dumps([{"slug": t, "organization": {"login": self.org}} for t in user.teams])
            )
        return httpx2.Response(404, json={"message": "Not Found"})
