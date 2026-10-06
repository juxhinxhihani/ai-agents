import asyncio

import pytest

from agent_hub.jobs import __main__ as jobs


async def test_loop_runs_until_stopped_and_survives_failures() -> None:
    stop = asyncio.Event()
    calls: list[str] = []

    async def ok() -> None:
        calls.append("ok")

    async def boom() -> None:
        calls.append("boom")
        stop.set()
        raise RuntimeError("job failed")

    task_ok = asyncio.create_task(jobs._loop(jobs.Job("ok", 3600, ok), stop))
    await jobs._loop(jobs.Job("boom", 3600, boom), stop)  # failure is logged, loop exits on stop
    await asyncio.wait_for(task_ok, timeout=1)
    assert calls[0] in {"ok", "boom"}
    assert "boom" in calls


async def test_main_stops_on_signal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jobs, "JOBS", [])
    loop = asyncio.get_running_loop()
    handlers: dict[int, object] = {}
    monkeypatch.setattr(loop, "add_signal_handler", handlers.__setitem__)
    task = asyncio.create_task(jobs.main())
    await asyncio.sleep(0)
    for cb in handlers.values():
        cb()  # type: ignore[operator]
    await asyncio.wait_for(task, timeout=1)
