"""Local inference never depends on a provider credential."""

import pytest


def test_local_generation_uses_context_and_real_weights():
    from apps.web import local_model

    if not local_model.available():
        pytest.skip("optional FLAN-T5 checkpoint unavailable")
    result = local_model.answer("Who is the depot manager of Meridian Logistics depot D08?")
    assert result["model_calls"] == 1
    assert result["tokens"] > 0
    assert result["documents"][0] == "depot-D08.txt"
    assert "Vasquez" in result["answer"]
    assert result["correct"] is True


def test_missing_local_weights_are_explicit(tmp_path, monkeypatch):
    from apps.web import local_model

    monkeypatch.setenv("ESP_FLAN_DIR", str(tmp_path))
    assert not local_model.available()
    with pytest.raises(FileNotFoundError):
        local_model.answer("Where is D08?")


def test_local_neuro_san_executes_a_real_model(monkeypatch):
    monkeypatch.delenv("AGENT_TOOL_PATH", raising=False)
    from apps.web import byok, local_model

    if not local_model.available():
        pytest.skip("optional FLAN-T5 checkpoint unavailable")
    result = byok.local_answer("Who is the depot manager of Meridian Logistics depot D08?")
    assert "Vasquez" in result["answer"]
    assert result["model_calls"] == 1 and result["tokens"] > 0
    assert result["network"] == "MeridianReader"
    assert result["correct"] is True


@pytest.mark.parametrize(("filename", "modes"), [
    ("2026-12-13-reader.json", (1, 3)),
    ("2026-12-15-linked.json", (1, 3, "linked")),
])
def test_published_reader_run_includes_misses_and_all_task_pairs(filename, modes):
    import json
    from pathlib import Path

    from esp.eval.tasks import TASKS, grade

    record = Path(__file__).parents[1] / "results/verification" / filename
    payload = json.loads(record.read_text(encoding="utf-8"))
    rows = payload["results"]
    assert payload["calls"] == sum(r["model_calls"] for r in rows) == len(TASKS) * len(modes)
    for width in modes:
        group = [r for r in rows if r["width"] == width]
        assert len(group) == len(TASKS)
        for row, task in zip(group, TASKS, strict=True):
            assert row["question"] == task.question and row["task_id"] == task.task_id
            assert row["hops"] == task.hops
            assert row["correct"] == grade(task, row["answer"])
            assert row["tokens"] > 0 and row["model_calls"] == 1
        assert sum(r["correct"] for r in group) == payload["correct"][str(width)] < len(TASKS)


def test_linked_reader_follows_real_references_without_task_answers():
    import re

    from apps.web.local_model import linked_context
    from esp.eval.corpus_tool import _DOCS

    for number in (4400, 4402, 4413):
        event = f"incident-INC-{number}.txt"
        contract = "contract-" + re.search(r"\bC-\d+", _DOCS[event])[0] + ".txt"
        depot = "depot-" + re.search(r"D\d+", _DOCS[contract])[0] + ".txt"
        names, prompt = linked_context(f"Which city serves incident INC-{number}?")
        assert names == [event, contract, depot]
        assert _DOCS[depot].splitlines()[1] in prompt
    names, _ = linked_context("Who manages depot D08?")
    assert names == ["depot-D08.txt"]


def test_fresh_reader_evidence():
    import json
    from pathlib import Path

    from esp.eval.fresh import FRESH
    from esp.eval.tasks import TASKS, grade

    path = Path(__file__).parents[1] / "results/verification/holdout/reader-fresh.json"
    data = json.loads(path.read_text(encoding="utf8"))
    assert len(data["results"]) == data["calls"] == 2 * len(FRESH)
    assert not {t.question for t in FRESH}.intersection(t.question for t in TASKS)
    for mode, count in (("best", 2), ("linked", 13)):
        rows = [r for r in data["results"] if r["mode"] == mode]
        for task, row in zip(FRESH, rows, strict=True):
            assert (row["task"], row["question"]) == (task.task_id, task.question)
            assert row["expected"] == task.answer
            assert grade(task, row["answer"]) is row["correct"]
        assert sum(row["correct"] for row in rows) == count


@pytest.mark.parametrize(
    "answer,strict", [("J. Vasquez Loading bays", False), ("J. Vasquez", True)]
)
def test_reader_separates_legacy_and_benchmark_grades(monkeypatch, answer, strict):
    from apps.web import byok, local_model
    from esp.eval import runner

    monkeypatch.setattr(local_model, "available", lambda: True)
    monkeypatch.setattr(runner, "_ask", lambda *_: (answer, {}, 0.01))
    monkeypatch.setattr(runner, "_requests", lambda _: 1)
    monkeypatch.setattr(runner, "_total_tokens", lambda _: 12)
    result = byok.local_answer("Who is the depot manager of Meridian Logistics depot D08?")
    assert result["correct"] is True
    assert result["benchmark_correct"] is strict
    assert result["benchmark_protocol"] == "answer-only-v1"
