import json
from collections import Counter

import pytest

from esp.eval import runner
from esp.eval.tasks import TASKS, Task, benchmark_grade, benchmark_question
from esp.genome.seeds import solo
from scripts.audit_answers import ROOT, audit, summarize


@pytest.mark.parametrize("reply", [
    "4500 or 7", "4500\nActually 7", "4500\n12 * 375 = 4500", "4500 4500", "not 4500",
    "Evidence: 4500", "4500?", "45,00", "4$500", "4500.5", "-4500", "4500\nwrong",
    "4500 and not stated", "4500\nAnswer: 4500", "4500 is incorrect", "",
])
def test_whole_reply_required(reply):
    assert not benchmark_grade(TASKS[13], reply)


def test_bare_answers_and_ties():
    assert benchmark_grade(TASKS[13], " 4,500. ")
    assert benchmark_grade(TASKS[7], "c-2119")
    assert not benchmark_grade(TASKS[7], "No single winner.\nEvidence: C-2100")
    assert not benchmark_grade(TASKS[7], "C-2100 and C-2101")
    assert not benchmark_grade(TASKS[3], "Brindle\nactually Eastgate")
    abstain = Task("A", "How many in 2025? Say not stated if absent.", "not stated", 1)
    assert benchmark_grade(abstain, "Not stated.")
    assert not benchmark_grade(abstain, "not stated 2025")
    assert not benchmark_grade(abstain, abstain.question)


def test_fitness_uses_strict_protocol_and_invalidates_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(runner, "NETWORK_DIR", tmp_path)
    prompts = []

    def reply(path, prompt):
        prompts.append(prompt)
        return "Brindle\nActually Eastgate", {"total_tokens": 10}, 0.1

    monkeypatch.setattr(runner, "_ask", reply)
    task = TASKS[3]
    assert runner.evaluate(solo(), [task]).accuracy == 0
    assert runner.evaluate(solo(), [task]).from_cache
    monkeypatch.setattr(runner, "BENCHMARK_PROTOCOL", "different")
    assert not runner.evaluate(solo(), [task]).from_cache
    assert prompts == [benchmark_question(task.question)] * 2


def ledger():
    return json.loads((ROOT / "docs/answer-audit.json").read_text(encoding="utf8"))


def test_public_ledger():
    data = ledger()
    rows = data["rows"]
    assert len(rows) == len({(r["task_id"], r["network"]) for r in rows}) == 114
    assert data["splits"] == summarize(rows)
    assert [sum(r[k] for r in rows) for k in
            ("legacy", "first_line", "reviewed", "strict")] == [53, 98, 99, 4]
    counts = Counter(r["verdict"] for r in rows)
    assert counts["explained"] == 46
    assert counts["ambiguous"] == 5
    assert counts["spelled_out"] == counts["evidence_only"] == 1
    assert all("answer" not in r and r["reason"] for r in rows)


def test_replay_local_archive():
    if not any((ROOT / "runs" / folder).exists() for folder in ("gemini-final", "gemini-v2")):
        pytest.skip("Raw Gemini checkpoints are local only")
    assert audit() == ledger()
