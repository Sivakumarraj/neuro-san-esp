"""Size transfer diagnostic under TRANSFER_PROTOCOL.md. Requires the full environment."""

import argparse
import json
import random
from pathlib import Path
from statistics import fmean, median, pstdev

from esp.lab import tasks
from esp.review import digest, save, source
from esp.study import features, interval, network, predict, rank_metrics, score, space


def design():
    groups = {}
    seen = set()
    for name, start, count, sizes in [
        ("training", 1001, 12, (2, 3, 4)),
        ("calibration", 1101, 10, (5,)),
        ("evaluation", 1201, 11, (6,)),
    ]:
        keys = [
            k
            for k in space()
            if len(network(k).agents) in sizes
            and (network(k).depth() >= 4) == (name == "evaluation")
        ]
        random.Random(start).shuffle(keys)
        groups[name] = []
        for i in range(count):
            seed = start + i
            group = keys[6 * i : 6 * i + 6]
            batch = tasks(seed, "search")
            if len(group) != 6 or len(set(batch)) != 24 or seen.intersection(batch):
                raise ValueError("Invalid split")
            seen.update(batch)
            groups[name].append((seed, group))
    return groups


def vector(key, jobs):
    items = [item for _, orders in jobs for item in orders]
    return [
        *features(key),
        fmean(j[0] for j in jobs) / 28,
        fmean(w for w, _ in items) / 14,
        fmean(v for _, v in items) / 29,
    ]


def disagreement(predictions):
    values = predictions["neighbor"]
    pick = values.index(max(values))
    return pstdev(p[pick] for p in predictions.values())


def risk(panels, limit):
    keep = [p for p in panels if p["spread"] <= limit]
    misses = sum(p["miss"] for p in keep)
    return dict(
        accepted=len(keep),
        misses=misses,
        risk=misses / len(keep) if keep else None,
        coverage=len(keep) / len(panels),
    )


def measure(panel):
    jobs = tasks(panel["seed"], "search")
    outcomes = [score(k, jobs) for k in panel["keys"]]
    panel.update(
        outcomes=outcomes,
        calls=sum(r["calls"] for r in outcomes),
        distinct=len({tuple(r["answers"]) for r in outcomes}),
    )


def run():
    import sklearn
    from sklearn.ensemble import (
        ExtraTreesRegressor,
        GradientBoostingRegressor,
        RandomForestRegressor,
    )
    from sklearn.linear_model import Ridge

    parts = design()
    training = []
    history = {}
    xs, ys = [], []
    for seed, keys in parts["training"]:
        panel = dict(seed=seed, keys=keys)
        measure(panel)
        training.append(panel)
        for k, r in zip(keys, panel["outcomes"], strict=True):
            xs.append(vector(k, tasks(seed, "search")))
            ys.append(r["score"])
            history[k] = r
    diversity = [p["distinct"] for p in training]
    cfg = dict(n_estimators=64, random_state=17)
    models = dict(
        ridge=Ridge(alpha=1.0),
        forest=RandomForestRegressor(**cfg),
        extra=ExtraTreesRegressor(**cfg),
        boosting=GradientBoostingRegressor(**cfg),
    )
    for model in models.values():
        model.fit(xs, ys)

    def forecast(seed, keys):
        vectors = [vector(k, tasks(seed, "search")) for k in keys]
        pred = dict(mean=[fmean(ys)] * 6, neighbor=[predict(history, k)["score"] for k in keys])
        for name, model in models.items():
            pred[name] = model.predict(vectors)
        preds = {
            name: [round(min(1.0, max(0.0, float(v))), 10) for v in values]
            for name, values in pred.items()
        }
        return dict(seed=seed, keys=keys, predictions=preds, spread=disagreement(preds))

    calibration = [forecast(*p) for p in parts["calibration"]]
    threshold = median(p["spread"] for p in calibration)
    evaluation = [forecast(*p) for p in parts["evaluation"]]
    # No evaluation outcome is generated until all predictions and the gate are frozen.
    for panel in evaluation:
        measure(panel)
        truth = [r["score"] for r in panel["outcomes"]]
        panel["metrics"] = {
            m: rank_metrics(pred, truth) for m, pred in panel["predictions"].items()
        }
        panel["miss"] = panel["metrics"]["neighbor"]["regret"] > 0
    summary = {}
    for name in evaluation[0]["metrics"]:
        rows = [p["metrics"][name] for p in evaluation]
        aggregate = {}
        for k in rows[0]:
            values = [r[k] for r in rows if r[k] is not None]
            aggregate[k] = fmean(values) if values else None
            if k in {"spearman", "kendall"}:
                aggregate[k + "_defined"] = len(values)
        aggregate["misses"] = sum(r["regret"] > 0 for r in rows)
        summary[name] = aggregate
    result = dict(
        training_distinct=diversity,
        evaluation_distinct=[p["distinct"] for p in evaluation],
        training_calls=sum(p["calls"] for p in training),
        calibration_calls=0,
        evaluation_calls=sum(p["calls"] for p in evaluation),
        neighbor_minus_mean=interval(
            [p["metrics"]["neighbor"]["mae"] - p["metrics"]["mean"]["mae"] for p in evaluation]
        ),
        threshold=threshold,
        all=risk(evaluation, 1.0),
        gated=risk(evaluation, threshold),
        models=summary,
    )
    data = dict(training=training, calibration=calibration, evaluation=evaluation)
    return dict(
        protocol="e70bb8a",
        source=source(),
        code=digest(Path(__file__).read_text("utf8")),
        sklearn=sklearn.__version__,
        digest=digest(data),
        summary=result,
        data=data,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    path = cli.parse_args().out
    if path.exists():
        cli.error("Choose a fresh JSON output file")
    report = run()
    save(path, report)
    print(json.dumps(report["summary"], indent=2))
