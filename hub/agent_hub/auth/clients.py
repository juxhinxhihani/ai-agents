"""OAuth clients: redirect policy, Dynamic Client Registration (RFC 7591), Client ID Metadata Documents."""

import asyncio
import ipaddress
import json
import socket
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

import httpx2
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_hub.config import Settings
from agent_hub.db.models import OAuthClient
from agent_hub.security.crypto import new_token, sha256_hex

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
CLI_CLIENT_ID = "agent-hub-cli"
CIMD_MAX_BYTES = 64 * 1024
CIMD_TTL = timedelta(hours=1)
AUTH_METHODS = {"none", "client_secret_basic", "client_secret_post"}
DCR_GRANTS = {"authorization_code", "refresh_token"}


class ClientError(Exception):
    def __init__(self, error: str, description: str) -> None:
        super().__init__(description)
        self.error = error
        self.description = description


def redirect_uri_allowed(uri: str, https_hosts: list[str]) -> bool:
    try:
        parts = urlsplit(uri)
    except ValueError:
        return False
    if parts.fragment or parts.username or parts.password or not parts.hostname:
        return False
    host = parts.hostname.lower()
    if parts.scheme == "https":
        return host in https_hosts
    return parts.scheme == "http" and host in LOOPBACK_HOSTS


def redirect_uri_matches(requested: str, registered: list[str]) -> bool:
    """Exact match, except loopback URIs where the port may vary (RFC 8252 section 7.3)."""
    if requested in registered:
        return True
    req = urlsplit(requested)
    if req.scheme != "http" or (req.hostname or "") not in LOOPBACK_HOSTS:
        return False
    for uri in registered:
        reg = urlsplit(uri)
        if (reg.scheme, reg.hostname, reg.path, reg.query) == (req.scheme, req.hostname, req.path, req.query):
            return True
    return False


def is_cimd_client_id(client_id: str) -> bool:
    parts = urlsplit(client_id)
    return parts.scheme == "https" and bool(parts.hostname) and parts.path not in ("", "/")


@dataclass(frozen=True)
class Registration:
    client: OAuthClient
    client_secret: str | None


def _str_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ClientError("invalid_client_metadata", f"{field} must be a list of strings")
    return value


async def register_dcr(db: AsyncSession, settings: Settings, body: dict[str, Any], ip: str | None) -> Registration:
    redirect_uris = _str_list(body.get("redirect_uris"), "redirect_uris")
    if not redirect_uris or len(redirect_uris) > 10:
        raise ClientError("invalid_redirect_uri", "between 1 and 10 redirect_uris are required")
    for uri in redirect_uris:
        if not redirect_uri_allowed(uri, settings.oauth_redirect_hosts):
            raise ClientError("invalid_redirect_uri", f"redirect URI not allowed: {uri}")
    grant_types = _str_list(body.get("grant_types", ["authorization_code", "refresh_token"]), "grant_types")
    if not set(grant_types) <= DCR_GRANTS or "authorization_code" not in grant_types:
        raise ClientError(
            "invalid_client_metadata", "grant_types must be authorization_code and optional refresh_token"
        )
    response_types = _str_list(body.get("response_types", ["code"]), "response_types")
    if response_types != ["code"]:
        raise ClientError("invalid_client_metadata", "response_types must be ['code']")
    method = body.get("token_endpoint_auth_method", "client_secret_basic")
    if method not in AUTH_METHODS:
        raise ClientError("invalid_client_metadata", "unsupported token_endpoint_auth_method")
    name = str(body.get("client_name") or "Unnamed client")[:200]
    client_uri = body.get("client_uri")
    secret = new_token() if method != "none" else None
    client = OAuthClient(
        client_id="ahc_" + new_token()[:32],
        client_secret_hash=sha256_hex(secret) if secret else None,
        name=name,
        client_uri=str(client_uri)[:500] if isinstance(client_uri, str) else None,
        redirect_uris=redirect_uris,
        grant_types=grant_types,
        token_endpoint_auth_method=str(method),
        registered_via="dcr",
        software_id=str(body.get("software_id"))[:200] if body.get("software_id") else None,
        created_by_ip=ip,
    )
    db.add(client)
    await db.flush()
    return Registration(client, secret)


async def _assert_public_host(host: str) -> None:
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ClientError("invalid_client", "client metadata host does not resolve") from exc
    for info in infos:
        addr = ipaddress.ip_address(info[4][0])
        if not addr.is_global:
            raise ClientError("invalid_client", "client metadata host is not public")


async def fetch_cimd(
    settings: Settings, client_id: str, transport: httpx2.AsyncBaseTransport | None = None
) -> dict[str, Any]:
    host = (urlsplit(client_id).hostname or "").lower()
    if host not in settings.oauth_cimd_hosts:
        raise ClientError("invalid_client", "client metadata host is not on the allowlist")
    if transport is None:
        await _assert_public_host(host)
    async with httpx2.AsyncClient(timeout=5.0, follow_redirects=False, transport=transport) as http:
        try:
            async with http.stream("GET", client_id, headers={"Accept": "application/json"}) as resp:
                if resp.status_code != 200:
                    raise ClientError("invalid_client", f"client metadata returned HTTP {resp.status_code}")
                chunks = bytearray()
                async for chunk in resp.aiter_bytes():
                    chunks += chunk
                    if len(chunks) > CIMD_MAX_BYTES:
                        raise ClientError("invalid_client", "client metadata document too large")
        except httpx2.HTTPError as exc:
            raise ClientError("invalid_client", "client metadata could not be fetched") from exc
    try:
        doc = json.loads(bytes(chunks))
    except ValueError as exc:
        raise ClientError("invalid_client", "client metadata is not valid JSON") from exc
    if not isinstance(doc, dict) or doc.get("client_id") != client_id:
        raise ClientError("invalid_client", "client_id in metadata does not match its URL")
    if not isinstance(doc.get("client_name"), str):
        raise ClientError("invalid_client", "client metadata needs client_name")
    redirect_uris = _str_list(doc.get("redirect_uris"), "redirect_uris")
    if not redirect_uris or not all(redirect_uri_allowed(u, settings.oauth_redirect_hosts) for u in redirect_uris):
        raise ClientError("invalid_client", "client metadata redirect_uris are not allowed")
    if doc.get("token_endpoint_auth_method", "none") != "none":  # nosec B105 B106
        raise ClientError("invalid_client", "only public CIMD clients (token_endpoint_auth_method=none) are supported")
    return doc


async def get_client(
    db: AsyncSession, settings: Settings, client_id: str, transport: httpx2.AsyncBaseTransport | None = None
) -> OAuthClient:
    """Look up a client; URL-formatted client ids are resolved as Client ID Metadata Documents."""
    if not client_id or len(client_id) > 500:
        raise ClientError("invalid_client", "unknown client")
    client = await db.scalar(select(OAuthClient).where(OAuthClient.client_id == client_id))
    if is_cimd_client_id(client_id):
        stale = (
            client is None
            or client.metadata_fetched_at is None
            or (datetime.now(UTC) - client.metadata_fetched_at > CIMD_TTL)
        )
        if stale:
            doc = await fetch_cimd(settings, client_id, transport)
            if client is None:
                client = OAuthClient(client_id=client_id, registered_via="cimd", token_endpoint_auth_method="none")  # nosec B105 B106
                db.add(client)
            client.name = str(doc["client_name"])[:200]
            client.client_uri = str(doc.get("client_uri"))[:500] if doc.get("client_uri") else None
            client.redirect_uris = list(doc["redirect_uris"])
            client.grant_types = ["authorization_code", "refresh_token"]
            client.metadata_fetched_at = datetime.now(UTC)
            await db.flush()
    if client is None:
        raise ClientError("invalid_client", "unknown client")
    if client.disabled_at is not None:
        raise ClientError("invalid_client", "client is disabled")
    return client


def check_secret(client: OAuthClient, secret: str | None) -> bool:
    if client.token_endpoint_auth_method == "none":  # nosec B105 B106
        return True
    return bool(secret) and client.client_secret_hash == sha256_hex(secret or "")


async def ensure_builtin_clients(db: AsyncSession) -> None:
    existing = await db.scalar(select(OAuthClient).where(OAuthClient.client_id == CLI_CLIENT_ID))
    if existing is None:
        db.add(
            OAuthClient(
                client_id=CLI_CLIENT_ID,
                name="Agent Hub CLI",
                redirect_uris=[],
                grant_types=[DEVICE_GRANT, "refresh_token"],
                token_endpoint_auth_method="none",  # nosec B105 B106
                registered_via="builtin",
            )
        )
        await db.commit()
