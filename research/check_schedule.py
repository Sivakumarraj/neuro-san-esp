"""Check frozen records, count actual costs and diagnose ties without refitting."""

import json
from pathlib import Path
from statistics import fmean

from esp.review import digest
from esp.schedule import CHAINS, METHODS, SEEDS, TRAIN, case, enumerate_best, summarize


def verify(folder):
    report = json.loads((folder / "summary.json").read_text("utf8"))
    rows = []
    same = identical = retained = 0
    seen = set()
    for seed in SEEDS:
        saved = json.loads((folder / f"{seed}.json").read_text("utf8"))
        d = saved["data"]
        assert d["seed"] == seed and saved["source"] == report["source"]
        assert digest(d) == saved["digest"]
        rows.append(d)
        targets = {}
        for offset, size in ((0, 24), (100, 32), (200, 48)):
            jobs = [case(seed * 1000 + offset + j) for j in range(size)]
            targets[size] = [enumerate_best(j) for j in jobs]
            seen.update(jobs)

        def check_score(key, result, size, targets=targets):
            assert result["calls"] == size * (1 + len(key.replace("0", "")))
            pairs = list(zip(result["answers"], targets[size], strict=True))
            assert all(0 < a <= b for a, b in pairs)
            assert result["score"] == fmean(a == b for a, b in pairs)

        arms = d["arms"]
        assert set(arms) == set(METHODS)
        starts = list(arms["random"]["history"])[:4]
        check_score(d["initial"], d["baseline"], 48)
        for a in arms.values():
            hist = a["history"]
            assert len(hist) == 16 and set(hist) <= set(TRAIN)
            assert list(hist) == starts + [s["pick"] for s in a["path"]]
            for k, outcome in hist.items():
                check_score(k, outcome, 24)
            assert a["calls"] == sum(x["calls"] for x in hist.values()) == 1536
            assert d["initial"] == max(starts, key=lambda k, h=hist: h[k]["score"])
            assert a["winner"] == max(hist, key=lambda k, h=hist: h[k]["score"])
            check_score(a["winner"], a["final"], 48)
            for i, step in enumerate(a["path"]):
                prior = list(hist)[: i + 4]
                assert not set(prior).intersection(step["pool"])
                assert step["pick"] in step["pool"]
                assert step["leader"] == max(prior, key=lambda k, h=hist: h[k]["score"])
        assert set(d["chains"]) == set(CHAINS)
        calls = 0
        for k, chain in d["chains"].items():
            check_score(k, chain["measured"], 32)
            calls += chain["measured"]["calls"]
        for method in ("guided", "diverse"):
            audits = [r for r in d["audit"] if r["method"] == method]
            for step, audit in zip(arms[method]["path"], audits, strict=True):
                scores = audit["scores"]
                assert set(scores) == {*step["pool"], step["leader"]} and len(scores) == 7
                for k, outcome in scores.items():
                    check_score(k, outcome, 32)
                    calls += outcome["calls"]
                pick = scores[step["pick"]]["score"]
                best = max(scores[k]["score"] for k in step["pool"])
                assert audit["missed"] == (best > pick)
                assert audit["both"] == (best > max(pick, scores[step["leader"]]["score"]))
        assert calls == d["audit_calls"]
        g, r = arms["guided"], arms["random"]
        same += g["winner"] == r["winner"]
        retained += g["winner"] == r["winner"] == d["initial"]
        identical += sum(
            x == y for x, y in zip(g["final"]["answers"], r["final"]["answers"], strict=True)
        )
    assert len(seen) == 104 * len(SEEDS)
    assert report["digest"] == digest(rows) and report["summary"] == summarize(rows)
    return dict(
        cases=len(seen),
        same_tree=same,
        both_retained=retained,
        equal_rewards=identical,
        digest=report["digest"],
    )


if __name__ == "__main__":
    print(json.dumps(verify(Path("experiments/schedule")), indent=2))
