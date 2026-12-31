"""Matched-cost scheduling experiment. Frozen design in SCHEDULE_PROTOCOL.md."""

import argparse
import json
import random
from bisect import bisect_right
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from statistics import fmean

from esp.lab import ROLES
from esp.review import check_output, digest, save, source
from esp.study import distance, interval, network, predict, space

FOUR = tuple(k for k in space() if len(network(k).agents) == 4)
CHAINS = tuple(k for k in FOUR if network(k).depth() == 4)
TRAIN = tuple(k for k in FOUR if k not in CHAINS)
METHODS = ("random", "unguided", "guided", "diverse")
SEEDS = range(901, 925)


def case(seed):
    rng = random.Random(seed)
    jobs = []
    for _ in range(10):
        start = rng.randrange(20)
        jobs.append((start, start + rng.randint(1, 8), rng.randint(1, 29)))
    return tuple(jobs)


@lru_cache(maxsize=4096)
def optimum(job):
    ordered = sorted(job, key=lambda x: x[1])
    ends = [end for _, end, _ in ordered]
    best = [0]
    for start, _, reward in ordered:
        best.append(max(best[-1], reward + best[bisect_right(ends, start)]))
    return best[-1]


def enumerate_best(job):
    # Independent feasibility check by enumerating subsets in start order.
    ordered = sorted(job)

    def walk(i, free):
        if i == len(ordered):
            return 0
        start, end, reward = ordered[i]
        skip = walk(i + 1, free)
        return skip if start < free else max(skip, reward + walk(i + 1, end))

    return walk(0, 0)


@lru_cache(maxsize=4096)
def priorities(job):
    keys = [(-v, b, -Fraction(v, b - a), b - a, -a, i) for i, (a, b, v) in enumerate(job)]
    return tuple(tuple(sorted(range(len(job)), key=lambda i, j=j: keys[i][j])) for j in range(6))


def execute(key, job):
    g = network(key)
    orders = priorities(job)
    calls = 0

    def visit(name, fixed):
        nonlocal calls
        calls += 1
        selected = list(fixed)
        for i in orders[ROLES.index(name)]:
            a, b, _ = job[i]
            if all(b <= job[j][0] or job[j][1] <= a for j in selected):
                selected.append(i)
        best = sum(job[j][2] for j in selected)
        passed = selected[: len(fixed) + 1] if name != g.top else []
        for child in g.agents[name].tools:
            best = max(best, visit(child, passed))
        return best

    return visit(g.top, []), calls


def score(key, jobs):
    runs = [execute(key, j) for j in jobs]
    answers = [value for value, _ in runs]
    correct = [v == optimum(j) for v, j in zip(answers, jobs, strict=True)]
    return dict(score=fmean(correct), answers=answers, calls=sum(c for _, c in runs))


def proposals(leader, unseen, diverse):
    unseen.sort(key=lambda k: sum(a != b for a, b in zip(k, leader, strict=True)))
    if not diverse:
        return unseen[:6]
    pool = unseen[:12]
    chosen = [pool.pop(0)]
    while len(chosen) < 6:
        k = max(pool, key=lambda k: min(distance(k, p) for p in chosen))
        chosen.append(k)
        pool.remove(k)
    return chosen


def search(seed, method, jobs):
    history = {k: score(k, jobs) for k in random.Random(seed).sample(TRAIN, 4)}
    path = []
    for i in range(12):
        unseen = [k for k in TRAIN if k not in history]
        random.Random(seed * 100 + i).shuffle(unseen)
        leader = max(history, key=lambda k: history[k]["score"])
        pool = unseen[:1] if method == "random" else proposals(leader, unseen, method == "diverse")
        predictions = {}
        pick = pool[0]
        abstain = False
        if method in ("guided", "diverse"):
            predictions = {k: predict(history, k) for k in pool}
            top = max(pool, key=lambda k: predictions[k]["score"])
            pred = predictions[top]
            abstain = pred["distance"] > 1.5 or pred["spread"] > 0.15
            if not abstain:
                pick = top
        path.append(
            dict(leader=leader, pool=pool, predictions=predictions, pick=pick, abstain=abstain)
        )
        history[pick] = score(pick, jobs)
    calls = sum(x["calls"] for x in history.values())
    if calls != 1536 or len(history) != 16:
        raise ValueError("Unmatched search budget")
    winner = max(history, key=lambda k: history[k]["score"])
    return dict(history=history, path=path, winner=winner, calls=calls)


def study(seed):
    train = [case(seed * 1000 + j) for j in range(24)]
    arms = {m: search(seed, m, train) for m in METHODS}
    hist = arms["guided"]["history"]
    initial = max(list(hist)[:4], key=lambda k: hist[k]["score"])
    chains = {k: predict(hist, k) for k in CHAINS}
    avg = fmean(v["score"] for v in hist.values())
    audit = [case(seed * 1000 + 100 + j) for j in range(32)]
    calls = 0
    for k, v in chains.items():
        v.update(mean=avg, measured=score(k, audit))
        calls += v["measured"]["calls"]
    rows = []
    for method in ("guided", "diverse"):
        for step in arms[method]["path"]:
            scores = {k: score(k, audit) for k in [*step["pool"], step["leader"]]}
            calls += sum(r["calls"] for r in scores.values())
            options = [scores[k]["score"] for k in step["pool"]]
            pick = scores[step["pick"]]["score"]
            leader = scores[step["leader"]]["score"]
            rows.append(
                dict(
                    method=method,
                    scores=scores,
                    missed=max(options) > pick,
                    both=max(options) > max(pick, leader),
                    advantage=pick - fmean(options),
                    abstain=step["abstain"],
                )
            )
    test = [case(seed * 1000 + 200 + j) for j in range(48)]
    for a in arms.values():
        a["final"] = score(a["winner"], test)
    return dict(
        seed=seed,
        arms=arms,
        initial=initial,
        baseline=score(initial, test),
        chains=chains,
        audit=rows,
        audit_calls=calls,
    )


def summarize(rows):
    chains = [p for d in rows for p in d["chains"].values()]
    report = dict(
        cases=48 * len(rows),
        initial_correct=sum(round(d["baseline"]["score"] * 48) for d in rows),
        initial_final_calls=sum(d["baseline"]["calls"] for d in rows),
        audit_calls=sum(d["audit_calls"] for d in rows),
        chain_mae=fmean(abs(p["score"] - p["measured"]["score"]) for p in chains),
        mean_mae=fmean(abs(p["mean"] - p["measured"]["score"]) for p in chains),
    )
    for m in METHODS:
        arms = [d["arms"][m] for d in rows]
        differences = [
            d["arms"][m]["final"]["score"] - d["arms"]["random"]["final"]["score"] for d in rows
        ]
        report[m] = dict(
            correct=sum(round(a["final"]["score"] * 48) for a in arms),
            calls=sum(a["calls"] for a in arms),
            final_calls=sum(a["final"]["calls"] for a in arms),
            delta_vs_random=interval(differences),
            wins=sum(x > 0 for x in differences),
            ties=differences.count(0),
            losses=sum(x < 0 for x in differences),
        )
        panels = [r for d in rows for r in d["audit"] if r["method"] == m]
        if panels:
            report[m].update(
                rounds=len(panels),
                abstained=sum(r["abstain"] for r in panels),
                missed=sum(r["missed"] for r in panels),
                both=sum(r["both"] for r in panels),
                advantage=fmean(r["advantage"] for r in panels),
            )
    return report


def run(folder, seeds=SEEDS):
    code = digest([source(), Path(__file__).read_text("utf8")])
    check_output(folder, protocol="9dc920d", source=code)
    rows = []
    unique = set()
    for seed in seeds:
        for offset, size in [(0, 24), (100, 32), (200, 48)]:
            for i in range(size):
                job = case(seed * 1000 + offset + i)
                if job in unique or optimum(job) != enumerate_best(job):
                    raise ValueError("Duplicate case or inconsistent oracle")
                unique.add(job)
        path = folder / f"{seed}.json"
        if path.exists():
            saved = json.loads(path.read_text("utf8"))
            data = saved.get("data", {})
            if (
                saved.get("source") != code
                or data.get("seed") != seed
                or digest(data) != saved.get("digest")
            ):
                raise ValueError("Invalid scheduling checkpoint")
        else:
            data = study(seed)
            save(path, dict(source=code, data=data, digest=digest(data)))
        rows.append(data)
    result = dict(protocol="9dc920d", source=code, digest=digest(rows), summary=summarize(rows))
    save(folder / "summary.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().out), indent=2))
