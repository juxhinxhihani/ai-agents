"""Scheduler process: `python -m agent_hub.jobs`.

Runs periodic jobs in one process. Jobs are registered in later phases
(GitHub user sync, token cleanup, audit retention, backup status).
"""

import asyncio
import contextlib
import signal
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from agent_hub.auth.github import GitHubProvider
from agent_hub.config import Settings, get_settings
from agent_hub.db.session import create_engine, create_sessionmaker
from agent_hub.jobs import tasks
from agent_hub.logging import configure_logging, get_logger
from agent_hub.security.crypto import TokenCipher

log = get_logger("agent_hub.jobs")


@dataclass(frozen=True)
class Job:
    name: str
    interval_seconds: int
    run: Callable[[], Awaitable[None]]


def build_jobs(settings: Settings, sessionmaker: async_sessionmaker[AsyncSession]) -> list[Job]:
    provider = GitHubProvider(settings)
    cipher = TokenCipher(settings.fernet_key.get_secret_value())

    def job(name: str, every: int, body: Callable[[AsyncSession], Awaitable[Any]]) -> Job:
        async def run() -> None:
            async with sessionmaker() as db:
                try:
                    meta = await body(db)
                    await tasks.record_status(db, name, ok=True, meta=meta if isinstance(meta, dict) else {})
                except Exception as exc:
                    await db.rollback()
                    await tasks.record_status(db, name, ok=False, error=f"{type(exc).__name__}: {exc}")
                    raise

        return Job(name, every, run)

    return [
        job("github_user_sync", 3600, lambda db: tasks.github_user_sync(db, settings, provider, cipher)),
        job("cleanup", 3600, tasks.cleanup),
        job("checks", 900, lambda db: tasks.run_checks(db, settings, settings.backup_status_file)),
    ]


JOBS: list[Job] = []


async def _loop(job: Job, stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await job.run()
            log.info("job.ok", job=job.name)
        except Exception:
            log.exception("job.failed", job=job.name)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=job.interval_seconds)


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, json=settings.env != "dev")
    engine = create_engine(settings)
    if not JOBS:
        JOBS.extend(build_jobs(settings, create_sessionmaker(engine)))
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)

    log.info("scheduler.start", jobs=[j.name for j in JOBS])
    try:
        await asyncio.gather(*(_loop(job, stop) for job in JOBS), stop.wait())
    finally:
        await engine.dispose()
    log.info("scheduler.stop")


if __name__ == "__main__":
    asyncio.run(main())
