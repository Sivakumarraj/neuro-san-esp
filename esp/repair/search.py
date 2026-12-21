"""Supervised selection of output policies against a fixed bank of agent replies."""
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from random import Random

from esp.eval.penalty_tool import ROUTES, Ledger, request
from esp.eval.tasks import Task, grade
from esp.repair.policy import Policy


@dataclass(frozen=True)
class Trial:
    task: Task
    reply: str


def collect(tasks: Sequence[Task], ask: Callable[[str], str], *, budget: int) -> list[Trial]:
    """One network request per task. Reject oversubscription before the first call.

    This caps network invocations, not the LLM calls or tokens inside each invocation.
    """
    if len(tasks) > budget:
        raise ValueError("Insufficient network request budget")
    return [Trial(t, ask(t.question)) for t in tasks]


@dataclass(frozen=True)
class Score:
    passed: tuple[bool, ...]
    verified: int
    review: int
    absolute_error: int
    numeric_pairs: int

    @property
    def correct(self) -> int:
        return sum(self.passed)


def assess(rows: Sequence[Trial], book: Ledger, policy: Policy) -> Score:
    passed = []
    verified = review = error = pairs = 0
    for row in rows:
        result = policy.apply(row.task.question, row.reply, book)
        passed.append(grade(row.task, result.reply))
        verified += bool(result.evidence)
        review += result.status == "review"
        if request(row.task.question):
            try:
                value = int(result.reply.strip().replace(",", "").removeprefix("$"))
            except ValueError:
                continue
            error += abs(value - int(row.task.answer))
            pairs += 1
    return Score(tuple(passed), verified, review, error, pairs)


def changes(before: Score, after: Score) -> tuple[int, int]:
    pairs = list(zip(before.passed, after.passed, strict=True))
    return pairs.count((False, True)), pairs.count((True, False))


@dataclass(frozen=True)
class Step:
    route: str
    failures: int
    gained: int
    lost: int
    accepted: bool


def evolve(rows: Sequence[Trial], book: Ledger, *, budget: int,
           random_seed: int | None = None) -> tuple[Policy, list[Step]]:
    """One parent, one mutation per proposal. Each route changes disjoint requests.

    Budget counts candidate evaluations. Supplying a seed selects the random
    control, with the same candidates, scoring, stopping and acceptance rule.
    """
    if not rows or budget < 0:
        raise ValueError("Expected training replies and a non-negative budget")
    rng = Random(random_seed) if random_seed is not None else None
    parent = Policy()
    score = assess(rows, book, parent)
    remaining = list(ROUTES)
    history = []
    while remaining and len(history) < budget:
        failures = Counter(
            query.kind for row, ok in zip(rows, score.passed, strict=True)
            if not ok and (query := request(row.task.question))
        )
        route = rng.choice(remaining) if rng else max(remaining, key=failures.__getitem__)
        remaining.remove(route)
        child = Policy((*parent.routes, route))
        trial = assess(rows, book, child)
        gained, lost = changes(score, trial)
        accepted = gained > 0 and lost == 0
        history.append(Step(route, failures[route], gained, lost, accepted))
        if accepted:
            parent, score = child, trial
    return parent, history
