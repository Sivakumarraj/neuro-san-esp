import pytest

from esp.eval.tasks import TASKS, grade
from scripts import budget_replay as replay
from scripts import gemini_pairs as pairs


@pytest.mark.parametrize("answer", ["anything except 4", "4 is incorrect", "not equal to 4"])
def test_numeric_denial(answer):
    assert not grade(next(t for t in TASKS if t.task_id == "T13"), answer)


def test_limits():
    assert not pairs.can_attempt(1, 0)
    assert pairs.can_attempt(1, 1)
    assert not pairs.can_attempt(2, 1)


def test_identity():
    identity = pairs.identity("designer")
    assert identity != pairs.identity("2cc4")
    for name in ("network_hash", "corpus_hash", "grader_hash"):
        assert identity[name]


def test_comparison(monkeypatch):
    monkeypatch.setattr(replay, "replay", lambda rows, seed: {
        "seed": seed, "child_fitness": {"guided": 1, "random": 0, "evolution": 1},
        "fallback": True})
    report = replay.compare([], range(3))
    assert report["fallbacks"] == 3
    assert report["mean_child"]["random"] == 0
    assert report["mean_child"]["guided"] == 1


def test_worker_mismatch():
    with pytest.raises(ValueError):
        pairs.validate_network({"genome_hash": "different"}, {"network_hash": "expected"})


def test_missing_only(tmp_path):
    spec = {"task_id": "T06", "network": "designer", "protocol": "reviewer-v1"}
    assert not pairs.legacy_complete(tmp_path, spec)
    path = pairs.checkpoint_path(tmp_path, spec)
    import json
    path.write_text(json.dumps(spec))
    assert pairs.legacy_complete(tmp_path, spec)
    assert not pairs.legacy_complete(tmp_path, dict(spec, network="2cc4"))


def test_timeout_retry_then_resume(monkeypatch, tmp_path, capsys):
    import logging
    import os
    import sys

    from apps.web import byok
    from esp import config
    from esp.eval import fresh, tasks

    monkeypatch.setattr(pairs, "ROOT", tmp_path)
    monkeypatch.setattr(tasks, "TASKS", TASKS[:1])
    monkeypatch.setattr(fresh, "FRESH", [])
    monkeypatch.setattr(pairs, "identity", lambda n: {"network_hash": n})
    monkeypatch.setattr(config, "load_env", lambda _: os.environ.update(GOOGLE_API_KEY="mock-key"))
    monkeypatch.setattr(config, "key_problem", lambda *args: False)
    monkeypatch.setattr(byok, "mismatched_key", lambda *args: False)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setattr(logging, "disable", lambda *_: None)
    argv = ["pairs", "--free-tier-confirmed"]
    monkeypatch.setattr(sys, "argv", argv)
    calls = []

    def fake(provider, key, network, question):
        calls.append(network)
        if len(calls) == 1:
            return {"status": "timeout"}
        return dict(answer=TASKS[0].answer, provider=provider, model=pairs.MODEL,
                    genome_hash=network, seconds=1, tokens=5, model_calls=1)

    monkeypatch.setattr(byok, "ask", fake)
    pairs.main()
    pairs.main()
    assert calls == ["designer", "2cc4"]
    argv.extend(["--retry-limits", "1"])
    pairs.main()
    pairs.main()
    assert calls == ["designer", "2cc4", "designer"]
    assert '"pairs": 1' in capsys.readouterr().out


def test_gap_plan_counts_each_network_separately(tmp_path):
    import json

    suites = [("fitness", TASKS[:2])]
    spec = pairs.original_spec("fitness", TASKS[0], "designer")
    pairs.checkpoint_path(tmp_path, spec).write_text(json.dumps(spec))
    gaps = pairs.gap_plan(tmp_path, suites)
    assert len(gaps) == 3
    assert (TASKS[0].task_id, "designer") not in gaps
    assert (TASKS[0].task_id, "2cc4") in gaps
    with pytest.raises(SystemExit):
        pairs.gap_plan(tmp_path, suites, expected=2)
