"""Frozen tie-breaking study. See docs/research/TIE_PROTOCOL.md."""

import json
import random
from pathlib import Path
from statistics import fmean

from esp.lab import SIZES, tasks
from esp.review import digest, save, source
from esp.study import interval, panel, predict, score, space

STARTS = ("10000", "00100", "00010", "00001")
SEEDS = range(801, 825)


def choose(preds, shuffle, seed):
    top = max(preds, key=lambda k: preds[k]["score"])
    best = preds[top]
    tied = [k for k, v in preds.items() if v["score"] == best["score"]]
    if best["distance"] > 1.5 or best["spread"] > 0.15:
        return next(iter(preds)), []
    return random.Random(seed).choice(tied) if shuffle else top, tied


def search(jobs, seed, method):
    hist = {k: score(k, jobs) for k in STARTS}
    path = []
    for i in range(12):
        rng = random.Random(seed * 100 + i)
        leader = max(hist, key=lambda k: hist[k]["score"])
        if method == "random":
            pick = rng.choice([k for k in space() if k not in hist])
            decision = {}
        else:
            pool = panel(hist, rng, "guided")
            preds = {k: predict(hist, k) for k in pool}
            pick, ties = choose(preds, method == "shuffle", seed * 100 + 50 + i)
            decision = dict(pool=list(pool), predictions=preds, ties=ties)
        path.append(dict(leader=leader, pick=pick, **decision))
        hist[pick] = score(pick, jobs)
    return dict(
        search=hist,
        path=path,
        winner=max(hist, key=lambda k: hist[k]["score"]),
        calls=sum(v["calls"] for v in hist.values()),
    )


def study(seed):
    jobs = tasks(seed, "search")
    arms = {m: search(jobs, seed, m) for m in ("first", "shuffle", "random")}
    diagnostic = tasks(seed, "audit")
    audit = []
    for i, step in enumerate(arms["first"]["path"]):
        ts = step["ties"]
        if len(ts) < 2:
            continue
        outcomes = {k: score(k, diagnostic) for k in [*ts, step["leader"]]}
        val = [outcomes[k]["score"] for k in ts]
        leader = outcomes[step["leader"]]["score"]
        audit.append(
            dict(
                step=i,
                first=ts[0],
                ties=ts,
                outcomes=outcomes,
                delta=fmean(val) - val[0],
                first_beats=val[0] > leader,
                expected_beats=fmean(x > leader for x in val),
                calls=sum(r["calls"] for r in outcomes.values()),
            )
        )
    initial = max(STARTS, key=lambda k: arms["first"]["search"][k]["score"])
    test = tasks(seed, "test")
    baseline = score(initial, test)
    for a in arms.values():
        a["final"] = score(a["winner"], test)
    return dict(seed=seed, initial=initial, baseline=baseline, arms=arms, audit=audit)


def summarize(rows):
    audit = [r for d in rows for r in d["audit"]]
    result = dict(tied_rounds=len(audit), diagnostic_calls=sum(r["calls"] for r in audit))
    if audit:
        result.update(
            {k: fmean(r[k] for r in audit) for k in ("delta", "first_beats", "expected_beats")}
        )
    result["start_correct"] = sum(sum(d["baseline"]["correct"]) for d in rows)
    for method in ("first", "shuffle", "random"):
        arms = [d["arms"][method] for d in rows]
        diff = [
            d["arms"][method]["final"]["score"] - d["arms"]["first"]["final"]["score"] for d in rows
        ]
        result[method] = dict(
            correct=sum(sum(a["final"]["correct"]) for a in arms),
            wins=sum(x > 0 for x in diff),
            ties=diff.count(0),
            losses=sum(x < 0 for x in diff),
            search_up=sum(a["winner"] not in STARTS for a in arms),
            final_up=sum(
                d["arms"][method]["final"]["score"] > d["baseline"]["score"] for d in rows
            ),
            search_calls=sum(a["calls"] for a in arms),
            final_calls=sum(a["final"]["calls"] for a in arms),
            delta_vs_first=interval(diff),
        )
    return result


def main():
    folder = Path("experiments/ties")
    all_jobs = [j for s in [*range(601, 613), *SEEDS] for kind in SIZES for j in tasks(s, kind)]
    if len(set(all_jobs)) != len(all_jobs):
        raise ValueError("Duplicate case")
    rows = [study(seed) for seed in SEEDS]
    for d in rows[:4]:
        train = tasks(d["seed"], "search")
        values = {k: score(k, train) for k in space()}
        d["ceiling"] = dict(
            space=len(values),
            best=max(v["score"] for v in values.values()),
            calls=sum(v["calls"] for v in values.values()),
            scores={k: v["score"] for k, v in values.items()},
        )
    for d in rows:
        save(folder / f"{d['seed']}.json", d)
    report = dict(
        protocol="1820eca",
        source=source(),
        code=digest(Path(__file__).read_text("utf8")),
        digest=digest(rows),
        summary=summarize(rows),
    )
    save(folder / "summary.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
