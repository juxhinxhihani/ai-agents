import asyncio
import os
import sys
from collections.abc import Awaitable, Callable, Coroutine, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, TypeVar
from urllib.parse import parse_qs, urlsplit

import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from testcontainers.community.postgres import PostgresContainer

from agent_hub.auth.github import GitHubProvider
from agent_hub.config import Settings, get_settings
from agent_hub.main import create_app
from tests.fakes.github import FakeGitHub

if sys.platform == "darwin":
    os.environ.setdefault("TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE", "/var/run/docker.sock")

BASE_URL = "https://hub.test"
HUB_ROOT = Path(__file__).resolve().parents[1]
T = TypeVar("T")


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    with PostgresContainer("postgres:18.6-alpine", driver="asyncpg") as pg:
        url = pg.get_connection_url()
        os.environ["DATABASE_URL"] = url
        get_settings.cache_clear()
        command.upgrade(Config(str(HUB_ROOT / "alembic.ini")), "head")
        get_settings.cache_clear()
        yield url


def run[R](coro: Coroutine[Any, Any, R]) -> R:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    # A loop is already running in this thread (Playwright sync API): run in a worker thread.
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


class Db:
    """Synchronous helper around a short-lived async session (tests are sync; the app runs in its own loop)."""

    def __init__(self, url: str) -> None:
        self.url = url

    def __call__(self, fn: Callable[[AsyncSession], Awaitable[T]]) -> T:
        async def go() -> T:
            engine = create_async_engine(self.url, poolclass=NullPool)
            try:
                async with async_sessionmaker(engine, expire_on_commit=False)() as session:
                    result = await fn(session)
                    await session.commit()
                    return result
            finally:
                await engine.dispose()

        return run(go())

    def sql(self, statement: str, **params: Any) -> list[Any]:
        async def go(s: AsyncSession) -> list[Any]:
            result = await s.execute(text(statement), params)
            return list(result.all()) if getattr(result, "returns_rows", False) else []

        return self(go)


@pytest.fixture
def db(postgres_url: str) -> Iterator[Db]:
    helper = Db(postgres_url)
    tables = helper.sql("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version'")
    helper.sql("TRUNCATE " + ", ".join(t[0] for t in tables) + " RESTART IDENTITY CASCADE")
    yield helper


@pytest.fixture
def github() -> FakeGitHub:
    fake = FakeGitHub()
    fake.add_user("admin1")
    fake.add_user("alice")
    fake.add_user("mallory")
    return fake


@pytest.fixture
def settings(postgres_url: str, tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        env="test",
        base_url=BASE_URL,
        database_url=postgres_url,
        storage_dir=tmp_path / "storage",
        secret_key=SecretStr("t" * 48),
        fernet_key=SecretStr(Fernet.generate_key().decode()),
        github_client_id="gh-client",
        github_client_secret=SecretStr("gh-secret"),
        github_base_url="https://github.test",
        github_api_url="https://api.github.test",
        admin_github_users=["admin1"],
    )


@pytest.fixture
def app(settings: Settings, github: FakeGitHub, db: Db) -> Any:
    return create_app(settings, identity_provider=GitHubProvider(settings, transport=github.transport()))


@pytest.fixture
def client(app: Any) -> Iterator[TestClient]:
    with TestClient(app, base_url=BASE_URL, follow_redirects=False) as c:
        yield c


def new_client(app: Any) -> TestClient:
    return TestClient(app, base_url=BASE_URL, follow_redirects=False)


def allow(db: Db, login: str) -> None:
    db.sql("INSERT INTO allowed_users (id, login) VALUES (uuidv7(), :l) ON CONFLICT DO NOTHING", l=login)


def login(client: TestClient, github: FakeGitHub, user: str, next_path: str = "/") -> Any:
    """Run the full GitHub sign-in flow through the fake provider."""
    start = client.get("/auth/github/start", params={"next": next_path})
    assert start.status_code == 303, start.text
    query = parse_qs(urlsplit(start.headers["location"]).query)
    code = github.issue_code(user)
    return client.get("/auth/github/callback", params={"code": code, "state": query["state"][0]})


def csrf_of(client: TestClient) -> str:
    page = client.get("/")
    marker = 'name="csrf_token" value="'
    start = page.text.index(marker) + len(marker)
    return page.text[start : page.text.index('"', start)]
