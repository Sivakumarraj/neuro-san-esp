"""Verify recovery without credentials or network access."""

import json
from datetime import UTC, datetime

import pytest

from scripts import pilot_session as session


def test_retry_rules():
    assert session.delay("time_limit", 1) >= 60
    assert session.delay("time_limit", 4) >= 60
    assert session.delay("time_limit", 5) is None
    assert session.delay("provider_error", 1) is None
    now = datetime(2026, 12, 22, 7, 59, tzinfo=UTC)
    assert 60 <= session.delay("quota", 1, now) <= 240


def test_resume_preserves_saved_answer(tmp_path, monkeypatch):
    pilot = session.pilot
    monkeypatch.setattr(pilot, "RUNS", tmp_path)
    events = []
    requests = []

    def fake(provider, key, digest, question, *, candidate):
        requests.append((digest, question))
        if len(requests) == 2:
            return {"status": "provider_error", "reason": "time_limit"}
        if len(requests) > 3:
            return {"status": "provider_error", "reason": "agent_exception"}
        return dict(
            answer="1",
            tokens=20,
            model_calls=1,
            model=pilot.MODEL,
            provider="gemini",
            genome_hash=digest,
        )

    monkeypatch.setattr(pilot.byok, "ask", fake)
    with pytest.raises(SystemExit, match="agent_exception"):
        session.run_seed(42, "dummy", events.append, lambda seconds: False)
    folder = tmp_path / "gemini/42"
    assert requests[1] == requests[2]
    assert requests.count(requests[0]) == 1
    assert len(list(folder.glob("attempt-*.json"))) == 4
    assert (
        json.loads((folder / "attempt-000001.json").read_text())["data"]["failure"] == "time_limit"
    )
    assert all("dummy" not in p.read_text() for p in folder.glob("*.json"))


def test_key_validation():
    assert not session.valid(["", "", ""])
    assert not session.valid(["same"] * 3)


def test_restart_quota(tmp_path):
    import os

    p = tmp_path / "attempt-000000.json"
    p.write_text(json.dumps({"data": {"failure": "quota"}}))
    start = datetime(2026, 12, 22, 7, 59, tzinfo=UTC)
    os.utime(p, (start.timestamp(), start.timestamp()))
    assert session.remaining_wait(tmp_path, start) == 181
    assert session.remaining_wait(tmp_path, start.replace(hour=9)) == 0
