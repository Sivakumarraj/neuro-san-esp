"""Deterministic allocation agents on the existing ESP Genome. No model driver."""

from __future__ import annotations

import random
from fractions import Fraction
from functools import lru_cache

from esp.genome.definition import Agent, Genome
from esp.genome.mutations import check

Job = tuple[int, tuple[tuple[int, int], ...]]
Tree = tuple[int, ...]
ROLES = ("Value", "Light", "Density", "Heavy", "Balance", "Input")
SIZES = {"search": 24, "audit": 32, "test": 48}


def case(seed: int) -> Job:
    rng = random.Random(seed)
    return rng.randint(14, 28), tuple((rng.randint(2, 14), rng.randint(3, 29)) for _ in range(8))


def tasks(seed: int, split: str) -> tuple[Job, ...]:
    start = seed * 1000 + list(SIZES).index(split) * 100
    return tuple(case(start + i) for i in range(SIZES[split]))


@lru_cache(maxsize=4096)
def optimum(job: Job) -> int:
    capacity, items = job
    values = [0] * (capacity + 1)
    for weight, value in items:
        for remaining in range(capacity, weight - 1, -1):
            values[remaining] = max(values[remaining], values[remaining - weight] + value)
    return values[capacity]


def genome(tree: Tree) -> Genome:
    """0 disables a worker. Otherwise the digit is a one-based parent ID."""
    if len(tree) != 5:
        raise ValueError("Expected five parent choices")
    agents = {}
    for i, parent in enumerate((0, *tree)):
        if type(parent) is not int or not 0 <= parent <= i:
            raise ValueError("Parent must precede the worker")
        if i and not parent:
            continue
        name = ROLES[i]
        if i:
            caller = ROLES[parent - 1]
            if caller not in agents:
                raise ValueError("Disabled parent")
            agents[caller].tools.append(name)
        agents[name] = Agent(
            name,
            f"Pack feasible orders using {name} priority.",
            f"Return the highest value feasible load under {name}.",
            can_search=True,
        )
    result = Genome(ROLES[0], agents)
    check(result)
    return result


@lru_cache(maxsize=4096)
def orders(job: Job):
    _, items = job
    keys = [(-v, w, -Fraction(v, w), -w, abs(2 * w - v), i) for i, (w, v) in enumerate(items)]
    return tuple(tuple(sorted(range(len(items)), key=lambda i, k=k: keys[i][k])) for k in range(6))


def execute(
    tree: Tree, job: Job, fail: int | None = None, retries: int = 0, *, network=None
) -> dict:
    """One transient failure may be retried once. Each agent visits its children once."""
    g = network or genome(tree)
    if retries not in (0, 1) or (
        fail is not None and fail not in [ROLES.index(a) for a in g.agents]
    ):
        raise ValueError("Invalid fault or retry limit")
    capacity, items = job
    priority = orders(job)
    trace = []

    def visit(name, prefix, caller):
        i = ROLES.index(name)
        event = dict(agent=name, parent=caller, input=prefix, status="ok", retry=0)
        trace.append(event)
        if i == fail:
            event["failure"] = "injected_timeout"
            if not retries:
                event["status"] = "failed"
                return -1, ()
            event["retry"] = 1
        room = capacity - sum(items[j][0] for j in prefix)
        picked = list(prefix)
        for j in priority[i]:
            if j not in picked and items[j][0] <= room:
                picked.append(j)
                room -= items[j][0]
        best = (sum(items[j][1] for j in picked), tuple(picked))
        # The root delegates independently. Descendants commit their first new order.
        passed = tuple(picked[: len(prefix) + 1]) if i else ()
        for child in g.agents[name].tools:
            candidate = visit(child, passed, name)
            if candidate[0] > best[0]:
                best = candidate
        event.update(value=best[0], output=best[1])
        return best

    value, load = visit(g.top, (), None)
    return dict(
        value=value,
        load=load,
        trace=trace,
        calls=sum(1 + t["retry"] for t in trace),
        status="complete" if value >= 0 else "failed",
    )


def grade(job: Job, run: dict) -> bool:
    limit, items = job
    load = run["load"]
    return (
        run["status"] == "complete"
        and len(load) == len(set(load))
        and all(type(i) is int and 0 <= i < len(items) for i in load)
        and sum(items[i][0] for i in load) <= limit
        and sum(items[i][1] for i in load) == run["value"] == optimum(job)
    )
