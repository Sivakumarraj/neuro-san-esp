"""One persistent allowance shared across workers, retries and restarts."""

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from esp.eval import ratelimit, runner
from esp.service import attempt_budget as budget


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    path = tmp_path / "budget.sqlite3"
    monkeypatch.setenv("ESP_ATTEMPT_DB", str(path))
    monkeypatch.setattr(ratelimit, "_stats", {"calls": 0})
    return path


def test_explicit_init_pause_and_resume(ledger):
    with pytest.raises(budget.Unavailable):
        ratelimit.reserve_attempt()
    assert not ledger.exists()
    budget.initialize(2)
    ratelimit.reserve_attempt()
    with pytest.raises(budget.Unavailable):
        budget.initialize(200)
    budget.set_limit(0)
    with pytest.raises(budget.Exhausted):
        ratelimit.reserve_attempt()
    budget.set_limit(2)
    ratelimit.reserve_attempt()
    with pytest.raises(budget.Exhausted):
        ratelimit.reserve_attempt()
    assert budget.status()["used"] == ratelimit.stats()["calls"] == 2
    ledger.unlink()
    with pytest.raises(budget.Unavailable):
        ratelimit.reserve_attempt()


def test_corrupt_ledger_refuses_dispatch(ledger):
    ledger.write_bytes(b"bad ledger")
    with pytest.raises(budget.Unavailable):
        ratelimit.reserve_attempt()
    assert ledger.read_bytes() == b"bad ledger"


@pytest.mark.parametrize("bad", ["", "relative.db"])
def test_bad_path_is_not_opt_out(ledger, monkeypatch, bad):
    monkeypatch.setenv("ESP_ATTEMPT_DB", bad)
    with pytest.raises(budget.Unavailable):
        ratelimit.reserve_attempt()


def test_rollover_and_clock_regression(ledger, monkeypatch):
    monkeypatch.setattr(budget, "_today", lambda: "2026-12-01")
    budget.initialize(1)
    ratelimit.reserve_attempt()
    monkeypatch.setattr(budget, "_today", lambda: "2026-12-02")
    assert budget.status()["used"] == 0
    ratelimit.reserve_attempt()
    monkeypatch.setattr(budget, "_today", lambda: "2026-12-01")
    with pytest.raises(budget.Unavailable):
        ratelimit.reserve_attempt()


def test_retry_counts_before_dispatch(ledger, monkeypatch):
    budget.initialize(1)
    calls = []

    def failed(client):
        calls.append(budget.status()["used"])
        raise OSError("transient")

    monkeypatch.setattr(ratelimit, "bucket_for", lambda *a: ratelimit.Bucket(10))
    call = ratelimit.paced(failed, lambda c: "dummy", lambda *a: ratelimit.Next("again"),
                           False, 10)
    with pytest.raises(budget.Exhausted):
        call(None)
    assert calls == [1]
    assert runner.daily_quota_exhausted(str(budget.Exhausted()))


def test_process_contention_and_restart(ledger):
    budget.initialize(11)
    script = """
from esp.service import attempt_budget as b
count = 0
for i in range(8):
    try:
        b.reserve()
        count += 1
    except b.Exhausted:
        break
print(count)
"""

    def worker(_):
        return int(subprocess.check_output(
            [sys.executable, "-c", script], cwd=Path(__file__).resolve().parents[1],
            env={**os.environ, "ESP_NO_DOTENV": "1"}, timeout=30))

    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(worker, range(4))) == 11
    assert worker(None) == 0
    assert budget.status()["used"] == 11


def test_optimizer_preflight_refuses_unfunded_state(ledger, tmp_path):
    from esp.service import preflight

    budget.initialize(0)
    checks = preflight.run_checks(state_dir=tmp_path)
    assert "daily attempts" in {item.name for item in preflight.failures(checks)}


def test_operator_services_share_the_budget():
    compose = (Path(__file__).resolve().parents[1] / "compose.yaml").read_text("utf8")
    for name in ("optimizer", "wake", "search", "experiment", "probe"):
        section = compose.split(f"\n  {name}:\n")[1].split("\n\n")[0]
        assert "ESP_ATTEMPT_DB: /app/state/attempts.sqlite3" in section
        assert "esp-state:/app/state" in section


def test_scheduled_server_installs_guards_before_startup(ledger, monkeypatch):
    from scripts import budgeted_server

    events = []
    monkeypatch.setattr(ratelimit, "install", lambda: events.append("gemini") or True)
    monkeypatch.setattr(ratelimit, "install_others", lambda: events.append("other") or [])
    monkeypatch.setattr(budgeted_server.runpy, "run_module",
                        lambda name, **kw: events.append(name))
    assert budgeted_server.main() == 1
    assert events == []
    budget.initialize(10)
    assert budgeted_server.main() == 0
    assert events == ["gemini", "other", "neuro_san.service.main_loop.server_main_loop"]


def test_streams_are_reserved_before_provider_io(ledger):
    class Driver:
        def _stream(self):
            yield "reply"

        async def _astream(self):
            yield "reply"

    import asyncio

    budget.initialize(1)
    ratelimit.guard_streams(Driver)
    ratelimit.guard_streams(Driver)
    assert list(Driver()._stream()) == ["reply"]

    async def stream():
        return [chunk async for chunk in Driver()._astream()]

    with pytest.raises(budget.Exhausted):
        asyncio.run(stream())


def test_readiness_does_not_compete_for_writer_lock(ledger):
    import sqlite3
    from contextlib import closing

    budget.initialize(1)
    with closing(sqlite3.connect(ledger)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        writer.execute("UPDATE budget SET used=1")
        assert budget.status()["remaining"] == 1
        writer.commit()
    assert budget.status()["remaining"] == 0
