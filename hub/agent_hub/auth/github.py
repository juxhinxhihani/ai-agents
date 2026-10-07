"""Identity providers. Only GitHub is enabled; others plug in behind `IdentityProvider`."""

from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx2
from authlib.integrations.httpx_client import AsyncOAuth2Client

from agent_hub.config import Settings

GITHUB_API_VERSION = "2022-11-28"


class IdentityError(Exception):
    """The provider rejected the login (bad code, revoked token, network failure)."""


@dataclass(frozen=True)
class ExternalIdentity:
    provider_user_id: int
    login: str
    name: str | None
    avatar_url: str | None
    access_token: str
    token_scopes: str
    org_member: bool | None = None  # None when no org is configured
    teams: list[str] = field(default_factory=list)


class IdentityProvider(Protocol):
    name: str

    def authorization_url(self, redirect_uri: str, state: str, code_verifier: str) -> str: ...

    async def exchange(self, code: str, redirect_uri: str, code_verifier: str) -> ExternalIdentity: ...

    async def refresh_identity(self, access_token: str) -> ExternalIdentity | None:
        """Re-read the identity with a stored token. None means the token is no longer valid."""
        ...


class GitHubProvider:
    name = "github"

    def __init__(self, settings: Settings, transport: httpx2.AsyncBaseTransport | None = None) -> None:
        self._s = settings
        self._transport = transport

    def _oauth_client(self) -> AsyncOAuth2Client:
        return AsyncOAuth2Client(
            client_id=self._s.github_client_id,
            client_secret=self._s.github_client_secret.get_secret_value(),
            code_challenge_method="S256",
            scope=self._s.github_scope,
            timeout=10.0,
            transport=self._transport,
        )

    def _api(self, token: str) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            base_url=self._s.github_api_url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": GITHUB_API_VERSION,
                "User-Agent": "agent-hub",
            },
            timeout=10.0,
            transport=self._transport,
        )

    def authorization_url(self, redirect_uri: str, state: str, code_verifier: str) -> str:
        client = self._oauth_client()
        url, _ = client.create_authorization_url(
            f"{self._s.github_base_url}/login/oauth/authorize",
            state=state,
            code_verifier=code_verifier,
            redirect_uri=redirect_uri,
            allow_signup="false",
        )
        return str(url)

    async def exchange(self, code: str, redirect_uri: str, code_verifier: str) -> ExternalIdentity:
        async with self._oauth_client() as client:
            try:
                token: dict[str, Any] = await client.fetch_token(
                    f"{self._s.github_base_url}/login/oauth/access_token",
                    code=code,
                    code_verifier=code_verifier,
                    redirect_uri=redirect_uri,
                )
            except Exception as exc:  # Authlib raises several error types
                raise IdentityError(f"token exchange failed: {type(exc).__name__}") from exc
        access = token.get("access_token")
        if not isinstance(access, str) or not access:
            raise IdentityError(str(token.get("error", "no access token returned")))
        identity = await self.refresh_identity(access, scopes=str(token.get("scope", "")))
        if identity is None:
            raise IdentityError("GitHub rejected the new token")
        return identity

    async def refresh_identity(self, access_token: str, scopes: str | None = None) -> ExternalIdentity | None:
        async with self._api(access_token) as api:
            try:
                resp = await api.get("/user")
                if resp.status_code in (401, 403):
                    return None
                resp.raise_for_status()
                user = resp.json()
                org_member: bool | None = None
                teams: list[str] = []
                if self._s.github_org:
                    org_member, teams = await self._org_info(api)
            except httpx2.HTTPError as exc:
                raise IdentityError(f"GitHub API error: {type(exc).__name__}") from exc
        return ExternalIdentity(
            provider_user_id=int(user["id"]),
            login=str(user["login"]).lower(),
            name=user.get("name"),
            avatar_url=user.get("avatar_url"),
            access_token=access_token,
            token_scopes=scopes if scopes is not None else resp.headers.get("x-oauth-scopes", ""),
            org_member=org_member,
            teams=teams,
        )

    async def _org_info(self, api: httpx2.AsyncClient) -> tuple[bool, list[str]]:
        org = self._s.github_org
        resp = await api.get(f"/user/memberships/orgs/{org}")
        if resp.status_code in (403, 404):
            return False, []
        resp.raise_for_status()
        if resp.json().get("state") != "active":
            return False, []
        teams: list[str] = []
        page = 1
        while page <= 10:
            tr = await api.get("/user/teams", params={"per_page": 100, "page": page})
            tr.raise_for_status()
            batch = tr.json()
            teams += [t["slug"] for t in batch if t.get("organization", {}).get("login", "").lower() == org.lower()]
            if len(batch) < 100:
                break
            page += 1
        return True, sorted(set(teams))
