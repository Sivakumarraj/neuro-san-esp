import json

import pytest

from apps.web import byok
from scripts import review_study


def test_resume_only_identical_plan(tmp_path):
    path = tmp_path / "run.json"
    plan = {"mode": "test", "attempt_limit": 3}
    state = review_study.resume(path, plan)
    assert state["rows"] == {}
    state["rows"]["test"] = {"status": "interrupted"}
    path.write_text(json.dumps(state), encoding="utf-8")
    assert review_study.resume(path, plan) == state
    with pytest.raises(ValueError, match="plan"):
        review_study.resume(path, plan | {"attempt_limit": 1})


def test_study_deduplicates_and_never_retries_unresolved(tmp_path, monkeypatch):
    from esp.eval.tasks import TASKS
    path = tmp_path / "run.json"
    calls = []

    def ask(provider, key, network, question, **options):
        assert provider == "qwen" and key == ""
        calls.append(question)
        return {"status": "timeout"}

    monkeypatch.setattr(byok, "ask", ask)
    pool = {"first": ("designer", None), "second": ("designer", None)}
    for _ in range(2):
        state = review_study.evaluate(path, pool, TASKS[:1], 3)
        assert len(state["rows"]) == 1
        assert not state["complete"]
    assert len(calls) == 1


def test_local_setup_installs_only_verified_weights(tmp_path, monkeypatch):
    import hashlib
    import io

    from scripts import local_setup

    target = tmp_path / "cached.gguf"
    monkeypatch.setattr(local_setup, "DIGEST", hashlib.sha256(b"verified").hexdigest())
    monkeypatch.setattr(local_setup, "urlopen", lambda *a, **k: io.BytesIO(b"broken"))
    with pytest.raises(ValueError):
        local_setup.install(target)
    assert not target.exists()
    monkeypatch.setattr(local_setup, "urlopen", lambda *a, **k: io.BytesIO(b"verified"))
    local_setup.install(target)
    monkeypatch.setattr(local_setup, "urlopen", lambda *a, **k: pytest.fail("cache miss"))
    local_setup.install(target)
    assert target.read_bytes() == b"verified"


def test_published_local_network_evidence():
    import hashlib
    from pathlib import Path

    from esp.eval.fresh import FRESH
    from esp.eval.tasks import TASKS, grade

    root = Path(__file__).resolve().parents[1] / "results/verification/2026-12-20"

    def load(name):
        return json.loads((root / f"{name}.json").read_text(encoding="utf-8"))

    search = load("search")
    proposal = search["examples"][0]
    assert search["model_calls"] == 0 and search["candidates"] == 188
    child, parent = load("genome"), load("parent")
    assert child["source_hash"] == proposal["genome"]
    assert parent["source_hash"] == proposal["parent"]
    assert child["hocon_sha256"] != parent["hocon_sha256"]
    assert child["inputs_sha256"] == parent["inputs_sha256"]
    study = load("study")
    assert study["complete"] and len(study["rows"]) == 4
    rows = list(study["rows"].values())
    assert {row["network"] for row in rows} == set(study["plan"]["arms"].values())
    assert {row["network"] for row in rows if row["correct"]} == {
        study["plan"]["arms"]["uniform_random"]}
    for row in [child, parent, *rows]:
        task = TASKS[0] if row in (child, parent) else FRESH[0]
        assert row["question"] == task.question
        assert grade(task, row["answer"]) == row["correct"]
        assert hashlib.sha256(row["hocon"].encode()).hexdigest() == row["hocon_sha256"]
        assert 0 < row["model_calls"] == row["attempts"] <= row["attempt_limit"]
        assert row["tokens"] > 0 and row["provider"] == "qwen"
        assert row["reported_models"] == [row["model"]]
    reader = load("reader")
    assert reader["calls"] == len(reader["results"]) == 51
    for width, count in reader["correct"].items():
        replies = [r for r in reader["results"] if str(r["width"]) == width]
        assert sum(grade(t, r["answer"]) for t, r in zip(TASKS, replies, strict=True)) == count
