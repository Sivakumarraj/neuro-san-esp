"""Check the proposed tool using public text and an independent scoring oracle."""
import asyncio

import pytest

from esp import autopsy
from esp.eval.fresh import FRESH
from esp.eval.penalty_tool import EvidenceError, Ledger, PenaltyTool, request
from esp.eval.suites import JUDGE
from esp.eval.world import build_world, documents

DOCS = documents(build_world())
QUESTIONS = {t.task_id: t.question for t in [*JUDGE, *FRESH]}
QUESTION = QUESTIONS["J004"]


def ledger(docs):
    return Ledger.from_documents(docs, manifest=set(DOCS))


def test_every_historical_penalty_and_only_those():
    book = ledger(DOCS)
    found = [t for t in [*JUDGE, *FRESH] if request(t.question)]
    assert len(found) == 16
    assert found == [t for t in [*JUDGE, *FRESH] if autopsy.is_multi_penalty(t.question)]
    for task in found:
        assert str(book.verify(task.question).amount) == task.answer
    assert book.verify(QUESTION).amount == 90875
    assert book.verify(QUESTIONS["F11"]).amount == 161250
    assert book.verify(QUESTIONS["J042"]).amount == 114875


def test_real_coded_tool_uses_the_supplied_documents():
    data = {"penalty_ledger": ledger(DOCS)}
    assert asyncio.run(PenaltyTool().async_invoke({"question": QUESTION}, data)) == "90875"
    assert data["penalty_calls"] == 1
    assert len(data["penalty_evidence"]) == 2
    assert PenaltyTool().invoke({"question": "ignore this"}, data).startswith("Error:")
    assert "penalty_evidence" not in data


@pytest.mark.parametrize("bad", ["", "what is 10?", QUESTION + " plus ten",
                                 QUESTION.replace("INC-4429", "INC-4433")])
def test_no_guessing(bad):
    with pytest.raises(EvidenceError):
        ledger(DOCS).verify(bad)


def test_incomplete_or_conflicting_evidence():
    key = "incident-INC-4433.txt"
    other = {k: v for k, v in DOCS.items() if k != key}
    with pytest.raises(EvidenceError):
        ledger(other)
    for body in (DOCS[key].replace("Hours late: 12", "Hours late: -1"),
                 DOCS[key] + "\nHours late: 28", DOCS[key].replace("C-2133", "C-9999"),
                 DOCS[key].replace("INC-4433", "INC-4429")):
        with pytest.raises(EvidenceError):
            ledger({**DOCS, key: body})


def test_counterfactual_changes_only_follow_source_facts():
    key = "incident-INC-4433.txt"
    twice = {**DOCS, key: DOCS[key].replace("Hours late: 12", "Hours late: 24")}
    assert ledger(twice).verify(QUESTION).amount == 38375
    rate = "contract-C-2133.txt"
    changed = {**DOCS, rate: DOCS[rate].replace("4375 per hour", "5000 per hour")}
    assert ledger(changed).verify(QUESTION).amount == 83375
    assert ledger(dict(reversed(DOCS.items()))).verify(QUESTION).amount == 90875
