import os
import sys
from collections.abc import Iterator

import pytest

# Docker Desktop on macOS exposes the socket under ~/.docker/run, which Ryuk cannot bind-mount.
if sys.platform == "darwin":
    os.environ.setdefault("TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE", "/var/run/docker.sock")

from testcontainers.community.postgres import PostgresContainer

POSTGRES_IMAGE = "postgres:18.6-alpine"


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    with PostgresContainer(POSTGRES_IMAGE, driver="asyncpg") as pg:
        yield pg.get_connection_url()
