"""Paired ESP-09 experiment. Candidate proposals never receive audit or final scores."""

from __future__ import annotations

import itertools
import math
import random
from functools import lru_cache
from statistics import correlation, fmean, pstdev

from esp.lab import SIZES, execute, genome, grade, tasks

METHODS = ("random", "greedy", "evolution", "guided", "diverse")
GUIDED = ("guided", "diverse")


def encode(t):
    return "".join(map(str, t))


@lru_cache(maxsize=1)
def space():
    return tuple(
        encode(t)
        for t in itertools.product(*(range(i + 2) for i in range(5)))
        if all(p < 2 or t[p - 2] for p in t)
    )


@lru_cache(maxsize=1024)
def network(key):
    return genome(tuple(map(int, key)))


@lru_cache(maxsize=1024)
def features(key):
    g = network(key)
    return (
        len(g.agents) / 6,
        g.depth() / 6,
        len(g.agents[g.top].tools) / 5,
        *(int(p == str(j)) for i, p in enumerate(key) for j in range(1, i + 2)),
    )


@lru_cache(maxsize=60000)
def distance(a, b):
    return math.dist(features(a), features(b))


def ranks(xs):
    return [sum(x < y for x in xs) + (xs.count(y) + 1) / 2 for y in xs]


def rank_metrics(pred, truth):
    if not pred or len(pred) != len(truth) or not all(map(math.isfinite, pred + truth)):
        raise ValueError("Expected finite paired scores")
    err = [p - y for p, y in zip(pred, truth, strict=True)]
    order = sorted(range(len(pred)), key=lambda i: -pred[i])
    pairs = [
        ((pred[i] - pred[j]), (truth[i] - truth[j])) for i, j in itertools.combinations(order, 2)
    ]
    scale = math.sqrt(sum(x != 0 for x, y in pairs) * sum(y != 0 for x, y in pairs))
    return dict(
        mae=fmean(map(abs, err)),
        rmse=math.sqrt(fmean(x * x for x in err)),
        spearman=correlation(ranks(pred), ranks(truth))
        if min(len(set(pred)), len(set(truth))) > 1
        else None,
        kendall=sum((x * y > 0) - (x * y < 0) for x, y in pairs) / scale if scale else None,
        top2=any(truth[i] == max(truth) for i in order[:2]),
        regret=max(truth) - truth[order[0]],
    )


def predict(history, key):
    # Local regression on three nearest measured genomes. No outcome for key is available.
    near = sorted(history, key=lambda k: distance(k, key))[:3]
    labels = [history[k]["score"] for k in near]
    return dict(
        score=fmean(labels),
        spread=pstdev(labels),
        distance=distance(near[0], key),
        calls=len(network(key).agents) * SIZES["search"],
    )


def neighbors(parent):
    for i in range(5):
        for j in range(i + 2):
            k = parent[:i] + str(j) + parent[i + 1 :]
            if k != parent and k in space():
                yield k


def panel(history, rng, arm):
    parents = sorted(history, key=lambda k: -history[k]["score"])
    # Random rotation among the three highest scoring parents preserves exploration.
    if arm != "greedy":
        head = parents[:3]
        rng.shuffle(head)
        parents = head + parents[3:]
    options = {}
    for p in parents:
        children = list(neighbors(p))
        rng.shuffle(children)
        for k in children:
            if k not in history:
                options.setdefault(k, p)
        if len(options) >= (6 if arm == "greedy" else 24):
            break
    keys = list(options)[:24]
    if len(keys) < 6:
        raise ValueError("Pool exhausted")
    if arm == "diverse":
        chosen = [keys.pop(0)]
        while len(chosen) < 6:
            nxt = max(keys, key=lambda k: min(distance(k, x) for x in chosen))
            chosen.append(nxt)
            keys.remove(nxt)
    else:
        chosen = keys[:6]
    return {k: options[k] for k in chosen}


def score(key, jobs):
    g = network(key)
    runs = [execute(tuple(map(int, key)), j, network=g) for j in jobs]
    correct = [grade(j, r) for j, r in zip(jobs, runs, strict=True)]
    return dict(
        score=fmean(correct),
        calls=sum(r["calls"] for r in runs),
        correct=correct,
        answers=[r["value"] for r in runs],
    )


def compare(seed: int, steps: int = 8, *, final=False, cancel=lambda: False) -> dict:
    if (
        type(seed) is not int
        or not 0 <= seed <= 1000000
        or type(steps) is not int
        or not 1 <= steps <= 12
    ):
        raise ValueError("Use a seed from 0 to 1000000 and 1-12 rounds")
    train = tasks(seed, "search")
    starts = random.Random(seed).sample(space(), 8)
    rounds = []
    arms = {}
    for arm in METHODS:
        hist = {k: score(k, train) for k in starts}
        trajectory = []
        for step in range(steps):
            if cancel():
                raise InterruptedError("Cancelled")
            rng = random.Random(seed * 100 + step)
            best = max(hist, key=lambda k: hist[k]["score"])
            if arm == "random":
                key = rng.choice([k for k in space() if k not in hist])
                parent = None
            else:
                pool = panel(hist, rng, arm)
                key = next(iter(pool))
                if arm in GUIDED:
                    preds = {k: predict(hist, k) for k in pool}
                    top = max(pool, key=lambda k: preds[k]["score"])
                    abstain = preds[top]["distance"] > 1.5 or preds[top]["spread"] > 0.15
                    if not abstain:
                        key = top
                    rounds.append(
                        dict(
                            seed=seed,
                            arm=arm,
                            step=step,
                            train=list(hist),
                            incumbent=best,
                            choice=key,
                            pool=list(pool),
                            parents=pool,
                            pred=preds,
                            abstain=abstain,
                            mean=fmean(v["score"] for v in hist.values()),
                            diversity=fmean(
                                distance(a, b) for a, b in itertools.combinations(pool, 2)
                            ),
                        )
                    )
                parent = pool[key]
            hist[key] = score(key, train)
            trajectory.append(
                dict(choice=key, parent=parent, best=max(v["score"] for v in hist.values()))
            )
        winner = max(hist, key=lambda k: hist[k]["score"])
        arms[arm] = dict(
            search=hist,
            winner=winner,
            trajectory=trajectory,
            calls=sum(v["calls"] for v in hist.values()),
        )
    # Audit only after every search has stopped. No label returns to the search.
    audit = tasks(seed, "audit")
    for r in rounds:
        if cancel():
            raise InterruptedError("Cancelled")
        pool = r["pool"]
        scores = {k: score(k, audit) for k in [*pool, r["incumbent"]]}
        labels = [scores[k]["score"] for k in pool]
        predictions = [r["pred"][k]["score"] for k in pool]
        best = max(labels)
        actual = scores[r["choice"]]["score"]
        inc = scores[r["incumbent"]]["score"]
        r.update(
            audit={k: v["score"] for k, v in scores.items()},
            observations=scores,
            tie=predictions.count(max(predictions)) > 1,
            miss=best > actual,
            upgrade=best > max(actual, inc),
            gap=best - actual,
            versus_uniform=actual - fmean(labels),
            metrics=rank_metrics(predictions, labels),
            mean_mae=fmean(abs(r["mean"] - x) for x in labels),
            calls=sum(v["calls"] for v in scores.values()),
        )
    report = dict(seed=seed, steps=steps, arms=arms, rounds=rounds)
    if final:
        test = tasks(seed, "test")
        finalists = {m: a["winner"] for m, a in arms.items()} | {"solo": "00000", "human": "11111"}
        report["test"] = {m: dict(key=k, **score(k, test)) for m, k in finalists.items()}
    return report


def interval(xs):
    rng = random.Random(911)
    boot = sorted(fmean(rng.choices(xs, k=len(xs))) for _ in range(4000))
    return [fmean(xs), boot[100], boot[3899]]


def summarize(reports):
    result = {}
    for arm in GUIDED:
        rows = [r for rep in reports for r in rep["rounds"] if r["arm"] == arm]
        accepted = [r for r in rows if not r["abstain"]]

        def avg(field, rows=rows):
            return fmean(r[field] for r in rows) if rows else None

        def metric(field, rows=rows):
            values = [r["metrics"][field] for r in rows if r["metrics"][field] is not None]
            return fmean(values) if values else None

        result[arm] = dict(
            n=len(rows),
            miss=sum(r["miss"] for r in rows),
            upgrade=sum(r["upgrade"] for r in rows),
            ties=sum(r["tie"] for r in rows),
            accepted=len(accepted),
            selective_risk=avg("miss", accepted),
            gap=avg("gap"),
            diversity=avg("diversity"),
            mean_mae=avg("mean_mae"),
            uniform_delta=avg("versus_uniform"),
            audit_calls=sum(r["calls"] for r in rows),
            **{m: metric(m) for m in ("mae", "rmse", "spearman", "kendall", "top2", "regret")},
        )
    if all("test" in r for r in reports):
        result["final"] = {
            m: dict(
                correct=sum(sum(r["test"][m]["correct"]) for r in reports),
                calls=sum(r["test"][m]["calls"] for r in reports),
                search_calls=sum(r["arms"][m]["calls"] for r in reports) if m in METHODS else 0,
                delta_vs_random=interval(
                    [r["test"][m]["score"] - r["test"]["random"]["score"] for r in reports]
                ),
            )
            for m in reports[0]["test"]
        }
        result["diverse_vs_guided"] = interval(
            [r["test"]["diverse"]["score"] - r["test"]["guided"]["score"] for r in reports]
        )
    return result
