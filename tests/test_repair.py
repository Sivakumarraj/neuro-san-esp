"""The oracle belongs to evaluation only. Search never sees the final set."""
from dataclasses import replace

import pytest

from esp.eval.penalty_tool import ROUTES, Ledger
from esp.eval.suites import JUDGE
from esp.eval.tasks import Task
from esp.eval.world import build_world, documents
from esp.repair.policy import Policy
from esp.repair.search import Trial, assess, evolve

DOCS = documents(build_world())
BOOK = Ledger.from_documents(DOCS, manifest=set(DOCS))
DIFF = next(t for t in JUDGE if t.task_id == "J004")
DEPOT = next(t for t in JUDGE if t.task_id == "J042")
UNRELATED = Task("other", "What is the current rate?", "50", 1)
ROWS = [Trial(DIFF, "500"), Trial(DEPOT, DEPOT.answer), Trial(UNRELATED, "50")]


def test_evolution_uses_failures_and_preserves_original():
    policy, history = evolve(ROWS, BOOK, budget=1)
    assert policy.routes == ("difference",)
    assert history[0].accepted and history[0].gained == 1
    assert ROWS[0].reply == "500"
    assert assess(ROWS, BOOK, policy).correct == 3
    assert policy.apply(UNRELATED.question, "50", BOOK).reply == "50"
    changed = [Trial(DIFF, DIFF.answer), Trial(DEPOT, "0")]
    assert evolve(changed, BOOK, budget=1)[0].routes == ("depot",)


def test_no_budget_no_change_and_no_repeat_candidates():
    assert evolve(ROWS, BOOK, budget=0) == (Policy(), [])
    with pytest.raises(ValueError):
        evolve(ROWS, BOOK, budget=-1)
    with pytest.raises(ValueError):
        evolve([], BOOK, budget=1)
    for seed in [None, 0, 21]:
        policy, history = evolve(ROWS, BOOK, budget=3, random_seed=seed)
        assert len({s.route for s in history}) == len(history) == len(ROUTES)
        assert policy.routes == ("difference",)
        assert (policy, history) == evolve(ROWS, BOOK, budget=3, random_seed=seed)


def test_reject_even_one_regression_despite_net_gain():
    mismatched = replace(DIFF, answer="500", accepted=())
    rows = [*ROWS, Trial(DIFF, "1"), Trial(mismatched, "500")]
    policy, history = evolve(rows, BOOK, budget=1)
    assert not policy.routes
    assert not history[0].accepted
    assert (history[0].lost, history[0].gained) == (1, 2)


def test_unresolved_evidence_does_not_fabricate_a_verified_amount():
    policy = Policy(("difference",))
    result = policy.apply(DIFF.question, "500", Ledger({}))
    assert result.reply == "" and result.status == "review"
    assert policy.apply(DIFF.question, "500", BOOK).status == "repaired"
    assert policy.apply(DIFF.question, "90875", BOOK).status == "verified"
    with pytest.raises(ValueError):
        Policy(("bogus",))


def test_budget_is_per_request_and_independent_of_number_of_mutations():
    calls = []
    def ask(q):
        calls.append(q)
        return "500"
    from esp.repair.search import collect
    with pytest.raises(ValueError):
        collect([DIFF, DEPOT], ask, budget=1)
    assert calls == []
    trials = collect([DIFF, DEPOT], ask, budget=2)
    for seed in (None, 123):
        evolve(trials, BOOK, budget=2, random_seed=seed)
    assert calls == [DIFF.question, DEPOT.question]
