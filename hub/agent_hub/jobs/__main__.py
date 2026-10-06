"""Scheduler process: `python -m agent_hub.jobs`.

Runs periodic jobs in one process. Jobs are registered in later phases
(GitHub user sync, token cleanup, audit retention, backup status).
"""

import asyncio
import contextlib
import signal
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from agent_hub.config import get_settings
from agent_hub.logging import configure_logging, get_logger

log = get_logger("agent_hub.jobs")


@dataclass(frozen=True)
class Job:
    name: str
    interval_seconds: int
    run: Callable[[], Awaitable[None]]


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
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)

    log.info("scheduler.start", jobs=[j.name for j in JOBS])
    await asyncio.gather(*(_loop(job, stop) for job in JOBS), stop.wait())
    log.info("scheduler.stop")


if __name__ == "__main__":
    asyncio.run(main())
