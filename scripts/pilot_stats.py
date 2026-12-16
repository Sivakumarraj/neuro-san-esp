"""Regrade the frozen pilot and emit JSON without credentials or model calls."""

import json
import sys
from math import comb
from pathlib import Path

import numpy as np

from esp.eval.fresh import FRESH
from esp.eval.tasks import TASKS, grade
from scripts.gemini_pairs import MODEL

root = Path(__file__).resolve().parents[1] / "results/verification/holdout"
record = json.loads((root / "gemini-pairs-2026-12-16.json").read_text("utf8"))
tasks = {t.task_id: t for t in (*TASKS, *FRESH)}
names = ["designer", "2cc4"]
rows = {}
for r in (item for suite in record["suites"] for item in suite["results"]):
    t = tasks[r["task_id"]]
    k = t.task_id, r["network"]
    assert k not in rows and k[1] in names and r["question"] == t.question
    assert r["model"] == MODEL and r["provider"] == "gemini" and r["protocol"] == "reviewer-v1"
    assert grade(t, r["answer"]) == r["correct"]
    rows[k] = r
timeouts = {
    tuple(s.split()[-3:-1]) for s in record["stops"] if s.endswith(("time_limit", "step_limit"))
} - rows.keys()
pending = [(i, n) for i in tasks for n in names if (i, n) not in rows and (i, n) not in timeouts]


def compare(ids):
    ids = [i for i in ids if all((i, n) in rows for n in names)]
    rng = np.random.default_rng(42)
    idx = rng.integers(len(ids), size=(20000, len(ids)))
    metrics = {}
    for key in ("correct", "tokens", "seconds", "model_calls"):
        a, b = np.array([[rows[i, n][key] for i in ids] for n in names], float)
        d = b - a if key == "correct" else a - b
        w, losses = int(sum(d > 0)), int(sum(d < 0))
        p = min(
            1, 2 * sum(comb(w + losses, j) for j in range(min(w, losses) + 1)) / 2 ** (w + losses)
        )
        metrics[key] = dict(
            designer=round(float(sum(a)), 3),
            esp=round(float(sum(b)), 3),
            wins=w,
            losses=losses,
            ties=len(ids) - w - losses,
            p=p,
            mean_gain=float(d.mean()),
            ci95=np.percentile(d[idx].mean(axis=1), [2.5, 97.5]).tolist(),
        )
    adj = 0
    for j, m in enumerate(sorted(metrics.values(), key=lambda m: m["p"])):
        adj = max(adj, min(1, (4 - j) * m["p"]))
        m["holm"] = adj
    return dict(ids=ids, metrics=metrics)


attempted = [i for i in tasks if all((i, n) in rows or (i, n) in timeouts for n in names)]
result = dict(
    saved=len(rows),
    pending=pending,
    timeouts=sorted(timeouts),
    timeout_as_wrong=dict(
        total=len(attempted),
        **{n: sum(rows.get((i, n), {}).get("correct", False) for i in attempted) for n in names},
    ),
    pooled=compare(tasks),
    fresh=compare([t.task_id for t in FRESH]),
    fitness=compare([t.task_id for t in TASKS]),
)
budget = json.loads((root / "equal-budget.json").read_text())
ok = [x for x in budget if "child_fitness" in x]
assert len(budget) == 10 and ok
result["replay"] = dict(
    valid=len(ok),
    fallback=sum(x["fallback"] for x in ok),
    distinct_splits=len({tuple(sorted(x["initial"])) for x in ok}),
    **{
        arm: float(np.mean([x["child_fitness"][arm] for x in ok]))
        for arm in ("random", "evolution", "guided")
    },
)
json.dump(result, sys.stdout, indent=2)
print()
