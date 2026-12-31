"""Independent enumeration of every target and arithmetic checks on exported scores."""

import itertools
import json
from pathlib import Path
from statistics import fmean

from esp.review_web import verified

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "experiments/allocation"


def oracle(job):
    budget, rows = job
    return max(
        sum(v for _, v in bundle)
        for n in range(len(rows) + 1)
        for bundle in itertools.combinations(rows, n)
        if sum(w for w, _ in bundle) <= budget
    )


def verify(d):
    def grade(item, phase):
        expected = [x["target"] for x in d["jobs"][phase]]
        flags = [x == y for x, y in zip(item["answers"], expected, strict=True)]
        assert flags == item["correct"] and fmean(flags) == item["score"]

    for method, arm in d["arms"].items():
        for row in arm["search"].values():
            grade(row, "search")
        assert d["test"][method]["key"] == max(
            arm["search"], key=lambda k, arm=arm: arm["search"][k]["score"]
        )
    for row in d["test"].values():
        grade(row, "test")
    for r in d["rounds"]:
        assert not set(r["pool"]) & set(r["train"])
        for k, v in r["observations"].items():
            grade(v, "audit")
            assert v["score"] == r["audit"][k]
        rejected = [r["audit"][k] for k in r["pool"] if k != r["choice"]]
        chosen = r["audit"][r["choice"]]
        assert r["miss"] == (max(rejected) > chosen)
        assert r["upgrade"] == (max(rejected) > max(chosen, r["audit"][r["incumbent"]]))


def check():
    summary = verified(FOLDER)
    data = [json.loads((FOLDER / f"{n}.json").read_text("utf8"))["data"] for n in summary["seeds"]]
    jobs = [j for d in data for part in d["jobs"].values() for j in part]
    assert len({json.dumps(x["job"]) for x in jobs}) == len(jobs)
    assert all(oracle(x["job"]) == x["target"] for x in jobs)
    for d in data:
        verify(d)
    diagnostics = dict(jobs=len(jobs), digest=summary["digest"], policies={})
    for method in data[0]["arms"]:
        arms = [d["arms"][method] for d in data]
        fixed = sum(a["winner"] in list(a["search"])[:8] for a in arms)
        policy = dict(initial_winners=fixed)
        diagnostics["policies"][method] = policy
        decisions = [r for d in data for r in d["rounds"] if r["arm"] == method]
        if not decisions:
            continue
        bins = [[] for _ in range(10)]
        hits = 0
        for r in decisions:
            for k, p in r["pred"].items():
                y = r["audit"][k]
                bins[min(9, int(10 * p["score"]))].append(y - p["score"])
                hits += y > r["audit"][r["choice"]]
        policy.update(
            better_rejected=hits,
            rejected=len(decisions) * 5,
            binned_accuracy_gap=sum(abs(sum(b)) for b in bins) / sum(map(len, bins)),
            defined_ranks=sum(r["metrics"]["spearman"] is not None for r in decisions),
            zero_spread_misses=sum(
                r["miss"] and r["pred"][r["choice"]]["spread"] == 0 for r in decisions
            ),
        )
    recovery = json.loads((ROOT / "experiments/recovery.json").read_text())
    diagnostics["recovery"] = {
        k: dict(
            correct=sum(r["correct"] for r in recovery if r["method"] == k),
            cost=sum(r["spend"] for r in recovery if r["method"] == k),
            harmful=sum(r["harmful"] for r in recovery if r["method"] == k),
        )
        for k in sorted({r["method"] for r in recovery})
    }
    return diagnostics


if __name__ == "__main__":
    result = check()
    print(json.dumps(result, indent=2))
    (FOLDER.parent / "diagnostics.json").write_text(json.dumps(result, indent=2), "utf8")
