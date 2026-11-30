"""Scoring, the fitness cache, and the surrogate.

Nothing here calls a language model. These are the properties that must hold
before any real evaluation is worth paying for.
"""

from __future__ import annotations

import json
import random

import numpy as np
import pytest

from esp.eval import runner
from esp.eval.corpus_tool import search
from esp.eval.tasks import TASKS, Task, build_tasks, normalise, score
from esp.eval.world import build_world, documents
from esp.genome.mutations import mutate
from esp.genome.seeds import designer_shaped, flat_pair, solo
from esp.surrogate.predictor import FEATURE_NAMES, Surrogate, features

# ------------------------------------------------------------------ the world

def test_world_is_deterministic():
    """Fitness compares candidates across generations. If the corpus differed
    between runs, those numbers would not be comparable at all."""
    assert documents(build_world()) == documents(build_world())
    assert [t.answer for t in build_tasks()] == [t.answer for t in build_tasks()]


def test_every_task_answer_is_findable_in_the_corpus():
    """A task whose answer appears nowhere is unanswerable, and would put a
    permanent ceiling on fitness that no topology could ever lift."""
    corpus = " ".join(documents(build_world()).values()).lower()
    for task in TASKS:
        assert task.answer.lower() in corpus or task.answer.isdigit(), task.task_id


def test_multi_hop_tasks_really_need_more_than_one_document():
    """If a single document answered a 'multi-hop' question, the task set would
    not be measuring what it claims to measure."""
    docs = documents(build_world())
    for task in TASKS:
        if task.hops < 2:
            continue
        holders = [name for name, body in docs.items()
                   if score(task.answer, body)]
        # The answer may sit in one document, but no single document also
        # contains the identifier the question starts from.
        starting_ids = [w for w in task.question.replace("?", "").split()
                        if w.startswith(("D0", "C-", "INC-"))]
        if not starting_ids or not holders:
            continue
        for holder in holders:
            assert not all(i in docs[holder] for i in starting_ids), \
                f"{task.task_id} answerable from {holder} alone"


# ------------------------------------------------------------------ scoring

@pytest.mark.parametrize("expected,produced,want", [
    ("Brindle", "Brindle", True),
    ("Brindle", "The depot is in Brindle.", True),
    ("Brindle", "brindle", True),
    ("4200", "the total is 4,200", True),
    ("4200", "4200", True),
    # the bug this guards: containment scored "4" as correct against the digits
    # inside an identifier, handing marks to a network that never searched
    ("4", "Incident INC-4429 was reported", False),
    ("4", "the depot has 4 bays", True),
    ("31", "312", False),
    ("Brindle", "Ashford", False),
    ("Brindle", "", False),
    # A number that ends a sentence mid-answer. The matcher refused any "."
    # after the number, so an explained answer scored wrong whenever it said
    # anything after the figure -- invisible while networks replied with the
    # bare value, and wrong on every answer the web page now asks for.
    ("4500", "The total penalty owed is 4500. INC-4401 affected it.", True),
    ("4500", "4500.5", False),
    ("4500", "a ratio of 1.4500", False),
    # A cause named without the key's article is the same cause.
    ("a bridge closure", "bridge closure", True),
    ("a bridge closure", "storm damage", False),
])
def test_score(expected, produced, want):
    assert score(expected, produced) is want


def test_normalise_strips_only_noise():
    assert normalise("  The Total is 4,200.  ") == "the total is 4200"


# ------------------------------------------------------------------ retrieval

def test_search_is_deterministic_and_identifier_weighted():
    first = search("depot D03 manager")
    assert first == search("depot D03 manager")
    assert first[0]["document"] == "depot-D03.txt"


def test_search_returns_nothing_for_an_empty_query():
    assert search("") == []


# ------------------------------------------------------------------ the cache

def test_cache_round_trips_and_is_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(runner, "NETWORK_DIR", tmp_path / "networks")

    genome = solo()
    calls = {"n": 0}

    def fake_ask(_path, _question):
        calls["n"] += 1
        # Real accounting, not an empty dict. A task that spends nothing is a
        # task that never reached a provider, and the runner refuses to cache
        # that -- so an empty payload here was testing the wrong thing.
        return "Brindle", {"totals": {"total_tokens": 4200}}, 0.01

    monkeypatch.setattr(runner, "_ask", fake_ask)

    first = runner.evaluate(genome, tasks=TASKS[:3])
    assert calls["n"] == 3
    assert first.from_cache is False

    second = runner.evaluate(genome, tasks=TASKS[:3])
    assert calls["n"] == 3, "a cached genome must cost nothing"
    assert second.from_cache is True
    assert second.accuracy == first.accuracy


def test_environment_failure_is_not_cached(tmp_path, monkeypatch):
    """The bug this guards: an unset AGENT_TOOL_PATH once pinned a permanent
    zero on a topology that had never actually run."""
    monkeypatch.setattr(runner, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(runner, "NETWORK_DIR", tmp_path / "networks")

    def always_raise(_path, _question):
        raise RuntimeError("no API key")

    monkeypatch.setattr(runner, "_ask", always_raise)

    with pytest.raises(EnvironmentError, match="refusing to cache"):
        runner.evaluate(solo(), tasks=TASKS[:3])
    assert not list((tmp_path / "cache").rglob("*.json"))


def test_a_single_task_failure_is_still_cached(tmp_path, monkeypatch):
    """One flaky task is a property of the candidate; every task failing is a
    property of the machine. Only the second is refused.

    The surviving tasks still spend tokens, which is what keeps this
    distinguishable from the zero-token case in
    `tests/test_zero_token_cache.py`: a partly-failed candidate is a real
    measurement, a candidate that called nothing is not.
    """
    monkeypatch.setattr(runner, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(runner, "NETWORK_DIR", tmp_path / "networks")

    state = {"n": 0}

    def flaky(_path, _question):
        state["n"] += 1
        if state["n"] == 1:
            raise RuntimeError("transient")
        return "Brindle", {"totals": {"total_tokens": 4200}}, 0.01

    monkeypatch.setattr(runner, "_ask", flaky)
    evaluation = runner.evaluate(solo(), tasks=TASKS[:3])
    assert len(list((tmp_path / "cache").rglob("*.json"))) == 1
    assert evaluation.accuracy < 1.0


def test_token_accounting_sums_nested_totals():
    accounting = {"a": {"total_tokens": 10}, "b": [{"total_tokens": 5}]}
    assert runner._total_tokens(accounting) == 15


def test_token_accounting_counts_neuro_sans_structure_once():
    """neuro-san's front man reports the run's total and the same usage again
    per model. Summing both doubled every token and dollar figure."""
    accounting = {"total_tokens": 1100, "prompt_tokens": 1000, "completion_tokens": 100,
                  "total_cost": 0.000325,
                  "models": {"openai": {"gpt-5.4-nano": {"total_tokens": 1100,
                                                         "total_cost": 0.000325}}}}
    assert runner._total_tokens(accounting) == 1100
    assert runner._cost(accounting) == 0.000325



def test_a_blown_recursion_cap_is_not_graded_as_the_answer(monkeypatch):
    """neuro-san reports a blown cap as the reply. "Recursion limit of 40"
    contains 40, the answer to J048 and P025, and was graded correct."""
    task = Task("X001", "How many incidents?", "40", 1)
    reply = "Recursion limit of 40 reached without hitting a stop condition."
    monkeypatch.setattr(runner, "_ask", lambda *a: (reply, {"total_tokens": 10}, 1.0))
    result = runner.run_suite("unused.hocon", [task], workers=1).results[0]
    assert result.correct is False
    assert result.infrastructure is True


@pytest.mark.parametrize("failure", [
    "OpenRouter free-models-per-day quota exhausted",
    "429 RESOURCE_EXHAUSTED: generate_content_free_tier_requests",
])
def test_daily_quota_stops_dispatch_and_keeps_completed_results(monkeypatch, failure):
    first, second, third = TASKS[:3]

    def ask(_network, question):
        if question == first.question:
            accounting = {"total_tokens": 10,
                          "models": {"gemini": {"gemini-3.5-flash-lite": {"total_tokens": 10}}}}
            return first.answer, accounting, 1.0
        if question == second.question:
            return failure, {}, 1.0
        pytest.fail("Dispatched a question after daily quota exhaustion")

    monkeypatch.setattr(runner, "_ask", ask)
    run = runner.run_suite("unused.hocon", [first, second, third], workers=1)
    assert run.results[0].correct
    assert run.results[0].reported_models["gemini"]["gemini-3.5-flash-lite"]["total_tokens"] == 10
    assert run.results[1].infrastructure
    assert run.results[2].status == "unattempted"
    assert run.tokens == 10
    with pytest.raises(runner.DailyQuotaExhausted):
        runner.refuse_unmeasured(run.results, run.tokens)


def test_an_account_that_runs_dry_mid_run_stops_the_run(monkeypatch):
    """neuro-san swaps a rejected key or an empty balance for one fixed message
    and returns it as the reply. It was graded as a wrong answer, and the run
    was cached at a score the account caused, not the network."""
    from neuro_san.internals.run_context.langchain.util.api_key_error_check import ApiKeyErrorCheck

    refused = ApiKeyErrorCheck.check_for_api_key_exception(Exception(
        "Error code: 400 - Your credit balance is too low to access the Anthropic API."))
    first, second = TASKS[0], TASKS[1]
    replies = {first.question: first.answer, second.question: refused}
    monkeypatch.setattr(runner, "_ask",
                        lambda _hocon, question: (replies[question], {"total_tokens": 10}, 1.0))
    run = runner.run_suite("unused.hocon", [first, second], workers=1)
    assert [r.correct for r in run.results] == [True, False]
    assert run.results[1].infrastructure is True
    with pytest.raises(runner.QuotaExhausted):
        runner.refuse_unmeasured(run.results, run.tokens)


# ------------------------------------------------------------------ surrogate

def test_feature_vector_matches_its_names():
    assert len(features(designer_shaped())) == len(FEATURE_NAMES)


def test_features_use_no_measured_quantity():
    """The surrogate must predict fitness from structure alone. If a feature
    needed a real evaluation, the surrogate could not save one."""
    genome = designer_shaped()
    assert np.array_equal(features(genome), features(genome.clone()))


def test_surrogate_declines_to_train_on_too_little_data():
    surrogate = Surrogate()
    surrogate.fit([solo()], [0.5])
    assert surrogate.trained is False
    assert surrogate.predict([solo()])[0] == pytest.approx(0.5)


def test_surrogate_learns_a_signal_it_can_actually_see():
    """Agent count is in the feature vector, so a fitness that depends only on
    agent count must be learnable. This tests the plumbing, not the science.

    Mutations are chained rather than all taken from one parent: a single step
    from a fixed genome yields only a few dozen distinct networks, and asking
    for more than exist spins forever.
    """
    rng = random.Random(4)
    genomes, targets, seen = [], [], set()
    frontier = [designer_shaped(), solo()]

    for _ in range(4000):
        if len(genomes) >= 40:
            break
        try:
            mutant, _ = mutate(rng.choice(frontier), rng)
        except Exception:
            continue
        digest = mutant.genome_hash()
        if digest in seen:
            continue
        seen.add(digest)
        genomes.append(mutant)
        targets.append(float(len(mutant.reachable())))
        if len(frontier) < 12:
            frontier.append(mutant)

    assert len(genomes) >= 30, f"only reached {len(genomes)} distinct genomes"

    surrogate = Surrogate(seed=0)
    quality = surrogate.report_quality(genomes, targets)
    assert quality.spearman > 0.5, quality


# --------------------------------------------------------------- fitness shape


def test_cost_objective_is_not_saturated_at_realistic_token_counts():
    """The token penalty must still respond around what candidates actually spend.

    TOKEN_SCALE was once 60,000 while measured candidates were spending
    278,532 to 396,378 tokens on the task set. Every candidate was past the cap,
    min() clipped them all to the same penalty, and the cost objective carried
    no gradient -- the search looked multi-objective while optimising accuracy
    alone. This pins the property rather than the constant.
    """
    from esp.eval.runner import Evaluation
    from esp.evolve.loop import fitness

    def at(tokens: int) -> float:
        return fitness(Evaluation("h", 0.8824, 0.0, tokens, 0.0, 1, 1))

    # Around the measured band, and half and double it.
    cheap, baseline, dear = at(130_000), at(260_160), at(520_000)
    assert cheap > baseline > dear, (cheap, baseline, dear)


def test_accuracy_outranks_cost():
    """A network that answers more must win, however much it spends -- otherwise
    evolution buys cheapness with correctness."""
    from esp.eval.runner import Evaluation
    from esp.evolve.loop import fitness

    accurate_and_dear = fitness(Evaluation("h", 1.0, 0.0, 900_000, 0.0, 6, 3))
    cheap_and_wrong = fitness(Evaluation("h", 0.82, 0.0, 50_000, 0.0, 1, 1))
    assert accurate_and_dear > cheap_and_wrong


def test_quota_failures_are_never_cached_as_a_score():
    """A daily provider cap does not fail every task at once. It starts failing
    them part-way through a candidate, so the all-errored guard misses it and a
    plausible partial score gets cached forever -- telling the search that a
    good network is mediocre. The whole evaluation must be refused instead.
    """
    from esp.eval.runner import TaskResult, _is_quota_failure

    starved = TaskResult("T01", 2, False, 0.0, "",
                         "Error calling model (RESOURCE_EXHAUSTED): 429 ...")
    genuine = TaskResult("T02", 2, False, 3.0, "Bristol", "")
    assert _is_quota_failure(starved)
    assert not _is_quota_failure(genuine)


def test_an_answer_that_mentions_incident_4429_is_not_a_quota_failure():
    """The quota check read "429" anywhere in the reply. Incident INC-4429 is
    in the corpus and three questions ask about it (T13, J004, J017), so a
    network that named it while answering had its whole evaluation refused as
    a quota failure, never cached, and paid for again on every resume. Only
    the error, or a reply that is neuro-san reporting an agent failure, can
    say the provider refused."""
    from esp.eval.runner import QuotaExhausted, TaskResult, _is_quota_failure, refuse_unmeasured

    for reply, correct in (("The depot servicing incident INC-4429's contract has 4 bays.", True),
                           ("INC-4429 was 14 hours late", False),
                           ("The total is 14290", False),
                           ("Quota rules are not stated in the documents", False)):
        result = TaskResult("T13", 4, correct, 3.0, reply)
        assert not _is_quota_failure(result), reply
        refuse_unmeasured([result], tokens=9_000)       # must not raise

    refused = TaskResult("T13", 4, False, 3.0,
                         "Agent stopped due to exception 429 RESOURCE_EXHAUSTED: quota")
    assert _is_quota_failure(refused)
    with pytest.raises(QuotaExhausted):
        refuse_unmeasured([refused], tokens=9_000)
    assert _is_quota_failure(TaskResult("T1", 1, False, 0.0, "You exceeded your current quota"))


# ------------------------------------------- a placeholder is not a measurement

def test_rank_quality_below_the_minimum_is_none_not_zero():
    """`spearman=+0.000` was returned without computing anything, and printed
    in the same shape as a real result. This project's whole argument is that
    its numbers were measured; a placeholder that reads like a measurement is
    the one kind of number it cannot ship."""
    from esp.surrogate.predictor import MIN_SAMPLES

    surrogate = Surrogate(seed=0)
    genomes = [designer_shaped(), solo(), flat_pair()]
    quality = surrogate.report_quality(genomes, [0.7868, 0.7842, 0.7816])

    assert quality.samples < MIN_SAMPLES
    assert quality.spearman is None
    assert quality.mae is None
    assert quality.measured is False
    assert "NOT MEASURED" in str(quality)
    assert "+0.000" not in str(quality)


def test_an_untrained_surrogate_admits_it_cannot_rank():
    """It returns the mean of its targets for every genome, so sorting on it is
    a no-op -- and Phase D then pays real budget for what it believes was an
    elite."""
    surrogate = Surrogate(seed=0)
    surrogate.fit([designer_shaped(), solo(), flat_pair()],
                  [0.7868, 0.7842, 0.7816])

    assert surrogate.ranks() is False
    predictions = surrogate.predict([designer_shaped(), solo(), flat_pair()])
    assert len(set(predictions.tolist())) == 1, (
        "predictions differ, so this test no longer pins the degenerate case")


# ---------------------------------------- rank correlation, with ties present

def test_rank_correlation_does_not_depend_on_input_order():
    """The bug this replaced.

    `argsort(argsort(x))` gives tied values arbitrary distinct ranks in the
    order they arrived, where Spearman requires them to share a midrank. So the
    same data permuted identically scored -0.143 and +0.143, and the correct
    answer was 0. A repository whose argument is that its numbers were measured
    cannot have a measurement that moves with list order.
    """
    import numpy as np

    from esp.surrogate.predictor import _spearman

    a = np.array([1.0, 1.0, 1.0, 0.875, 0.875, 0.75, 0.75, 0.75])
    b = np.array([0.75, 1.0, 0.875, 0.75, 1.0, 0.875, 0.75, 1.0])
    order = [3, 0, 5, 7, 1, 6, 2, 4]

    assert _spearman(a, b) == pytest.approx(_spearman(a[order], b[order]))


def test_tied_values_share_a_rank():
    """Independent of any permutation: on this pair every distinct value of `a`
    maps to the full spread of `b`, so the honest answer is no correlation."""
    import numpy as np

    from esp.surrogate.predictor import _spearman

    a = np.array([1.0, 1.0, 1.0, 0.875, 0.875, 0.75, 0.75, 0.75])
    b = np.array([0.75, 1.0, 0.875, 0.75, 1.0, 0.875, 0.75, 1.0])
    assert _spearman(a, b) == pytest.approx(0.0, abs=1e-9)


def test_a_perfect_ordering_is_still_one():
    import numpy as np

    from esp.surrogate.predictor import _spearman

    a = np.array([0.1, 0.2, 0.3, 0.4, 0.5])
    assert _spearman(a, a * 3 + 1) == pytest.approx(1.0)
    assert _spearman(a, -a) == pytest.approx(-1.0)


def test_a_constant_vector_correlates_with_nothing():
    """An untrained surrogate predicts one constant. That has to come back as
    zero rather than as a nan that propagates into a published figure -- and
    without reaching the correlation at all, because the variance of six
    identical floats is 1.1e-16 rather than zero and an exact test for zero
    let it through.
    """
    import warnings

    import numpy as np

    from esp.surrogate.predictor import _spearman

    flat = np.full(6, 0.78)
    with warnings.catch_warnings():
        warnings.simplefilter("error")          # a warning here is the bug
        assert _spearman(flat, np.arange(6.0)) == 0.0
        assert _spearman(np.arange(6.0), flat) == 0.0


def test_the_published_verdicts_survive_the_correction():
    """The fix moved the committed figures by at most 0.015 and changed no
    verdict. Pinned so that is a fact rather than a memory."""
    from esp.eval import measurements
    from esp.surrogate.predictor import Surrogate

    found = measurements.load()
    genomes = [m.genome for m in found]
    values = [m.fitness for m in found]

    surrogate = Surrogate()
    for seed in range(6):
        quality = surrogate.report_quality(genomes, values, seed=seed)
        assert quality.measured
        assert quality.spearman > 0.2, (
            f"seed {seed}: {quality.spearman:+.4f} no longer beats chance")
        assert quality.beats_random


def test_the_cache_never_answers_one_exam_with_another(monkeypatch, tmp_path):
    """Keyed by genome alone, a network measured on new questions was handed
    its old seventeen-question result -- the wrong exam, reported as this one."""
    from esp.eval import runner
    from esp.eval.bank import BANK
    from esp.genome.seeds import SEEDS

    monkeypatch.setattr(runner, "CACHE_DIR", tmp_path / "cache")
    genome = SEEDS["solo"]()
    default = runner.cache_path_for(genome)
    other = runner.cache_path_for(genome, BANK[:5])
    assert default == tmp_path / "cache" / f"{genome.genome_hash()}.json"
    assert other != default and other.parent.parent.name == "suites"
    assert runner.cache_path_for(genome, BANK[:5]) == other
    assert runner.cache_path_for(genome, BANK[:6]) != other


def test_the_cache_never_answers_one_search_setting_with_another(monkeypatch, tmp_path):
    """The search width and the step cap are not in the genome hash. A network
    measured at 3 documents was served from the cache to a run at 10."""
    from esp.eval import corpus_tool
    from esp.genome import definition
    from esp.genome.seeds import SEEDS

    monkeypatch.setattr(runner, "CACHE_DIR", tmp_path / "cache")
    genome = SEEDS["solo"]()
    default = runner.cache_path_for(genome)
    assert default == tmp_path / "cache" / f"{genome.genome_hash()}.json"
    monkeypatch.setattr(corpus_tool, "MAX_RESULTS", 10)
    wider = runner.cache_path_for(genome)
    monkeypatch.setattr(definition, "MAX_STEPS", 10)
    shorter = runner.cache_path_for(genome)
    assert len({default, wider, shorter}) == 3


def test_the_judged_width_search_returns_what_the_pair_was_judged_with(monkeypatch):
    """The studio serves the held-out pair through JudgedWidthSearch beside
    networks on the process-wide width. Its width is the judged one, and no
    argument a model sends can change either class's width."""
    from esp.eval import corpus_tool
    from esp.evolve import paid

    monkeypatch.setattr(corpus_tool, "MAX_RESULTS", 3)
    wide, plain = corpus_tool.JudgedWidthSearch(), corpus_tool.CorpusSearch()
    assert corpus_tool.JudgedWidthSearch.width == paid.WINNER_SEARCH_RESULTS

    def documents(tool, **extra):
        return tool.invoke({"query": "incident", **extra}, {}).count("\n--- ") + 1

    assert documents(wide) == paid.WINNER_SEARCH_RESULTS
    assert documents(plain) == 3
    assert documents(wide, max_results=50) == paid.WINNER_SEARCH_RESULTS
    assert documents(plain, max_results=50) == 3


def test_a_cached_measurement_records_its_settings_and_reads_back(monkeypatch, tmp_path):
    from esp.genome.seeds import SEEDS

    monkeypatch.setattr(runner, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(runner, "NETWORK_DIR", tmp_path / "networks")
    monkeypatch.setattr(runner, "_ask", lambda *a: ("Brindle", {"total_tokens": 100}, 1.0))
    genome = SEEDS["solo"]()
    runner.evaluate(genome, tasks=TASKS[:2], use_cache=False)
    stored = json.loads(runner.cache_path_for(genome, TASKS[:2]).read_text())
    assert stored["settings"] == runner.run_settings()
    assert runner.evaluate(genome, tasks=TASKS[:2]).from_cache is True
