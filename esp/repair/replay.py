"""Paired output repair study. Judge supplies feedback. Fresh is retrospective test only."""
import json
from dataclasses import asdict
from statistics import mean

from esp import uncertainty
from esp.eval import accounting
from esp.eval.fresh import FRESH
from esp.eval.penalty_tool import ROUTES, Ledger
from esp.eval.suites import JUDGE
from esp.eval.tasks import grade
from esp.eval.world import build_world, documents
from esp.repair.policy import Policy
from esp.repair.search import Trial, assess, changes, evolve


def inspect_log(path, ids):
    """Require one complete, unambiguous pair for every task. Count shared inputs once."""
    logs = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    keys = [(r["task_id"], chunk["repeat"]) for chunk in logs for r in chunk["results"]]
    if (len({r["genome_hash"] for r in logs}) != 1
            or len(keys) != len(set(keys))
            or set(keys) != {(ref, repeat) for ref in ids for repeat in (0, 1)}
            or any(r["infrastructure"] for chunk in logs for r in chunk["results"])):
        raise ValueError("Expected one genome and two complete, distinct repeats per task")
    return {"tokens": sum(accounting.tokens_in(r) for r in logs),
            "historical_list_usd": round(sum(accounting.cost_in(r, "listed_cost")
                                              for r in logs), 8)}


def _rows(split, index, tasks):
    path = uncertainty.RESULTS / uncertainty.PAIRS[split][index]
    usage = inspect_log(path, [t.task_id for t in tasks])
    runs = uncertainty.load(path)
    rows = []
    for task in tasks:
        replies = runs.answers.get(task.task_id, [])
        if len(replies) != 2:
            raise ValueError(f"Expected two complete replies for {task.task_id}")
        if [grade(task, r) for r in replies] != runs.right[task.task_id]:
            raise ValueError(f"Historical grade drift on {task.task_id}")
        rows.extend(Trial(task, answer) for answer in replies)
    return runs.genome_hash, rows, usage


def replay(*, budget: int = 2, seeds: int = 20) -> dict:
    if seeds < 1:
        raise ValueError("At least one random ordering required")
    docs = documents(build_world())
    book = Ledger.from_documents(docs, manifest=set(docs))
    return {name: _compare(index, book, budget, seeds)
            for index, name in enumerate(("designer", "2cc4"))}


def _compare(index, book, budget, seeds):
    genome, train, training_usage = _rows("judge", index, JUDGE)
    directed = evolve(train, book, budget=budget)
    random = [evolve(train, book, budget=budget, random_seed=i) for i in range(seeds)]
    # The selectors have finished before we load any test replies.
    other, test, test_usage = _rows("fresh", index, FRESH)
    if genome != other:
        raise ValueError("Cannot pool different genomes")
    base = assess(test, book, Policy())

    def evaluate(policy, history):
        score = assess(test, book, policy)
        gained, lost = changes(base, score)
        return {"routes": list(policy.routes), "history": [asdict(s) for s in history],
                "right": score.correct, "gained": gained, "lost": lost,
                "checked": score.verified, "review": score.review,
                "absolute_error": score.absolute_error, "numeric_pairs": score.numeric_pairs}

    controls = [evaluate(*outcome) for outcome in random]
    audit = []
    for split, rows in (("judge", train), ("fresh", test)):
        for n, row in enumerate(rows):
            result = directed[0].apply(row.task.question, row.reply, book)
            if result.status != "unchanged":
                audit.append({"split": split, "task_id": row.task.task_id, "repeat": n % 2,
                              "original": row.reply, **asdict(result)})
    return {"audit": audit, "shared_log_usage": {"judge": training_usage, "fresh": test_usage},
            "genome": genome, "train_runs": len(train), "test_runs": len(test),
            "budget": budget, "original": evaluate(Policy(), []),
            "always": evaluate(Policy(ROUTES), []), "directed": evaluate(*directed),
            "random": controls, "random_mean": mean(r["right"] for r in controls)}
