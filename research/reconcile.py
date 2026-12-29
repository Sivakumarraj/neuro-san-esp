"""Join frozen decisions to alternative labels and to the incumbent at each step."""

import json
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "esp09"


def reconcile():
    rows = []
    for line in (DATA / "decision-traces.jsonl").read_text("utf8").splitlines():
        r = json.loads(line)
        if r["source"] != "three_way_simulation":
            continue
        seed, arm, step = r["seed"], r["arm"], r["step"]
        ref = json.loads(
            (ROOT.parent / f"runs/three-way-v2/simulation/{seed}/report.json").read_text("utf8")
        )
        assert ref["simulated"] and not ref["totals"]["model_calls"]
        d = next(x for x in ref["decisions"] if x["arm"] == arm and x["step"] == step)
        keys = [c["genome_hash"] for c in r["candidates"]]
        assert keys == d["candidates"] and len(set(keys)) == 12
        assert not set(keys).intersection(t[0] for t in d["training"])
        assert r["selected_hash"] == d["digest"] and r["gated_objectives"] == d["gated"]
        if d["predictions"]:
            assert d["predictions"] == [c["predicted_fitness"] for c in r["candidates"]]
        assert ref["arms"][arm]["search"][8 + step] == d["digest"]
        prior = max(ref["search_records"][t[0]]["fitness"] for t in d["training"])
        s = [c["counterfactual_search_fitness"] for c in r["candidates"]]
        h = [c["counterfactual_holdout_fitness"] for c in r["candidates"]]
        i = keys.index(d["digest"])
        assert abs(s[i] - ref["search_records"][d["digest"]]["fitness"]) < 1e-6
        rows.append(
            dict(
                seed=seed,
                arm=arm,
                step=step,
                chosen=keys[i],
                prior=prior,
                search=s[i],
                best_search=max(s),
                search_miss=max(s) > s[i],
                improves=max(s) > max(round(prior, 6), s[i]),
                holdout_miss=max(h) > h[i],
                chosen_holdout=h[i],
                random_expectation=fmean(h),
                better=sum(x > h[i] for x in h),
                beat_final_search=max(s) > round(ref["arms"][arm]["search_fitness"], 6),
            )
        )
    assert len(rows) == 36
    return rows


if __name__ == "__main__":
    rows = reconcile()
    (DATA / "comparison.json").write_text(json.dumps(rows, indent=2), "utf8")
    for arm in ("guided", "evolution", "random"):
        part = [r for r in rows if r["arm"] == arm]
        print(
            arm,
            {
                k: sum(r[k] for r in part)
                for k in ("search_miss", "improves", "holdout_miss", "better", "beat_final_search")
            },
            fmean(r["chosen_holdout"] - r["random_expectation"] for r in part),
        )
