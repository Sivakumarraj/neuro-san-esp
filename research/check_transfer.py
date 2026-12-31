"""Recompute transfer outcomes and the primary comparison without fitting any model."""

import json
from pathlib import Path
from statistics import fmean, median, pstdev

from esp.lab import tasks
from esp.review import digest
from esp.study import interval, score
from research.transfer import design


def verify(path):
    report = json.loads(path.read_text("utf8"))
    data = report["data"]
    summary = report["summary"]
    assert digest(data) == report["digest"]
    assert report["protocol"] == "e70bb8a"
    for name, panels in design().items():
        rows = data[name]
        assert [(r["seed"], r["keys"]) for r in rows] == panels
        calls = 0
        for r in rows:
            if name != "training":
                forecasts = r["predictions"]
                assert all(len(v) == 6 and all(0 <= x <= 1 for x in v) for v in forecasts.values())
                i = forecasts["neighbor"].index(max(forecasts["neighbor"]))
                assert r["spread"] == pstdev(values[i] for values in forecasts.values())
            if name == "calibration":
                assert "outcomes" not in r
                continue
            answers = [score(k, tasks(r["seed"], "search")) for k in r["keys"]]
            assert r["outcomes"] == answers
            assert r["distinct"] == len({tuple(a["answers"]) for a in answers})
            calls += sum(a["calls"] for a in answers)
        assert summary[name + "_calls"] == calls
    limit = median(r["spread"] for r in data["calibration"])
    assert limit == summary["threshold"]
    diffs = []
    for name, stats in summary["models"].items():
        misses = []
        errors = []
        for row in data["evaluation"]:
            predicted = row["predictions"][name]
            actual = [x["score"] for x in row["outcomes"]]
            mae = sum(abs(a - b) for a, b in zip(predicted, actual, strict=True)) / 6
            assert abs(row["metrics"][name]["mae"] - mae) < 1e-12
            errors.append(mae)
            miss = actual[predicted.index(max(predicted))] < max(actual)
            misses.append(miss)
            if name == "neighbor":
                assert row["miss"] == miss
                diffs.append(row["metrics"][name]["mae"] - row["metrics"]["mean"]["mae"])
        assert abs(fmean(errors) - stats["mae"]) < 1e-12
        assert sum(misses) == stats["misses"]
    assert interval(diffs) == summary["neighbor_minus_mean"]
    accepted = [r for r in data["evaluation"] if r["spread"] <= limit]
    assert len(accepted) == summary["gated"]["accepted"]
    assert sum(r["miss"] for r in accepted) == summary["gated"]["misses"]
    return report["digest"]


if __name__ == "__main__":
    print(verify(Path("experiments/transfer.json")))
