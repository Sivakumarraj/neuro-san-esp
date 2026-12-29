"""Verify recovery without credentials or network access."""

import json
from datetime import UTC, datetime

import pytest

from scripts import pilot_session as session


def test_retry_rules():
    assert session.delay("time_limit", 1) >= 60
    assert session.delay("time_limit", 4) >= 60
    assert session.delay("time_limit", 5) is None
    for reason in ("provider_error", "agent_exception", "interrupted"):
        assert session.delay(reason, 1) == 90
        assert session.delay(reason, 2) is None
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
    assert len(list(folder.glob("attempt-*.json"))) == 5
    assert requests[3] == requests[4]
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


def test_vault_roundtrip_and_corruption():
    class Store:
        CRED_TYPE_GENERIC = 1
        CRED_PERSIST_LOCAL_MACHINE = 2

        def CredWrite(self, record, flags):
            record["CredentialBlob"] = record["CredentialBlob"].encode("utf-16-le")
            self.record = record

        def CredRead(self, name, kind, flags):
            assert name == self.record["TargetName"]
            return self.record

    store = Store()
    keys = ["one", "two", "three"]
    session.save_keys(store, keys)
    assert session.load_keys(store) == keys
    store.record["CredentialBlob"] = b"{}"
    with pytest.raises(ValueError):
        session.load_keys(store)


@pytest.mark.parametrize("failure", ["provider_error", "agent_exception", "interrupted"])
def test_restart_only_unfinished(tmp_path, monkeypatch, failure):
    pilot = session.pilot
    monkeypatch.setattr(pilot, "RUNS", tmp_path)
    calls = []

    def ask(provider, key, digest, question, *, candidate):
        calls.append((digest, question))
        if len(calls) == 2:
            if failure == "interrupted":
                raise SystemExit("power loss")
            return {"status": "provider_error", "reason": failure}
        if len(calls) == 4:
            return {"status": "provider_error", "reason": "step_limit"}
        return dict(answer="1", tokens=20, model_calls=1, model=pilot.MODEL,
                    provider="gemini", genome_hash=digest)

    monkeypatch.setattr(pilot.byok, "ask", ask)
    with pytest.raises(SystemExit):
        session.run_seed(43, "dummy", lambda _: None, lambda _: True)
    folder = tmp_path / "gemini/43"
    before = {p: p.read_bytes() for p in folder.glob("*.json")}
    with pytest.raises(SystemExit, match="step_limit"):
        session.run_seed(43, "dummy", lambda _: None, lambda _: False)
    assert calls[1] == calls[2] and calls.count(calls[0]) == 1
    assert all(p.read_bytes() == data for p, data in before.items())


@pytest.mark.parametrize(("reason", "count", "remaining"), [
    ("time_limit", 1, 55), ("time_limit", 2, 120), ("time_limit", 3, 185),
    ("rate_limit", 1, 80), ("rate_limit", 2, 171),
])
def test_restart_uses_same_pair_cooldown(tmp_path, reason, count, remaining):
    import os
    from datetime import timedelta

    start = datetime(2026, 12, 22, 7, 59, tzinfo=UTC)
    for i in range(count + 1):
        path = tmp_path / f"attempt-{i:06}.json"
        data = dict(failure=reason, task_id="t", genome_hash="a" if i else "other")
        path.write_text(json.dumps(dict(data=data)))
        os.utime(path, (start.timestamp(), start.timestamp()))
    assert session.remaining_wait(tmp_path, start + timedelta(seconds=10)) == remaining
