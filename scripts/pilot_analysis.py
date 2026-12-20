"""Read completed pilot reports offline. The unit of comparison is a search seed."""

import argparse
import json
import os
from pathlib import Path
from statistics import mean

if __name__ == "__main__":
    os.environ["ESP_NO_DOTENV"] = "1"

from scripts import three_way as pilot


def read(folder, seed, simulated):
    report = json.loads((folder / "report.json").read_text("utf8"))
    config = json.loads((folder / "protocol.json").read_text("utf8"))
    digest = report.pop("checksum")
    if (
        pilot.checksum(report) != digest
        or pilot.checksum(config) != report["protocol"]
        or report["seed"] != seed
        or config["seed"] != seed
        or report["simulated"] != simulated
        or config["live"] == simulated
        or report["code"] != config["code"]
        or report["grading"] != pilot.BENCHMARK_PROTOCOL
    ):
        raise ValueError(f"Report mismatch in {folder}")
    report["common_protocol"] = pilot.checksum(
        {k: v for k, v in config.items() if k not in ("seed", "starts")}
    )
    return report


def paired(values):
    return dict(
        mean=round(mean(values), 8),
        minimum=round(min(values), 8),
        maximum=round(max(values), 8),
        positive=sum(v > 0 for v in values),
        ties=values.count(0),
        negative=sum(v < 0 for v in values),
    )


def inference(deltas):
    """Two-sided exact sign tests for paired fitness, conditional on non-ties."""
    from scipy.stats import binomtest

    from esp.evolve.pool import holm

    results = {}
    for name, values in deltas.items():
        wins = sum(x > 0 for x in values)
        n = sum(x != 0 for x in values)
        test = binomtest(wins, n) if n else None
        results[name] = {
            "decisive": n, "wins": wins, "ties": len(values) - n,
            "p_raw": test.pvalue if test else 1.0,
            "win_fraction_95": list(test.proportion_ci()) if test else None,
        }
    for name, adjusted in holm({k: v["p_raw"] for k, v in results.items()}).items():
        results[name]["p_holm"] = adjusted
    return results


def analyse(reports):
    seeds = [r["seed"] for r in reports]
    if (
        len(set(seeds)) != len(seeds)
        or len({(r["common_protocol"], r["simulated"]) for r in reports}) != 1
    ):
        raise ValueError("Need distinct seeds with common protocol and mode")
    comparisons = {}
    for name in ("random", "evolution", "designer", "solo"):
        deltas = [r["guided_minus_baseline"][name] for r in reports]
        comparisons[name] = {metric: paired([d[metric] for d in deltas]) for metric in deltas[0]}
        comparisons[name]["same_winner_seeds"] = sum(
            r["arms"]["guided"]["winner"] == r["arms"][name]["winner"] for r in reports
        )
    guided = [d for r in reports for d in r["decisions"] if d["arm"] == "guided"]
    sensitivity = {}
    for scale in (0, 0.5, 2):

        def score(m, scale=scale):
            return m["accuracy"] + scale * (m["fitness"] - m["accuracy"])

        changes = {}
        for arm in pilot.ARMS:
            changes[arm] = sum(
                max(r["arms"][arm]["search"], key=lambda g, r=r: score(r["search_records"][g]))
                != r["arms"][arm]["winner"]
                for r in reports
            )
        sensitivity[str(scale)] = dict(
            search_winner_changes=changes,
            fixed_finalist_guided_minus={
                name: round(
                    mean(
                        score(r["arms"]["guided"]["judge"]) - score(r["arms"][name]["judge"])
                        for r in reports
                    ),
                    8,
                )
                for name in comparisons
            },
        )
    return dict(
        simulated=reports[0]["simulated"],
        grading=reports[0]["grading"],
        code=reports[0]["code"],
        seeds=seeds,
        fitness_sign_tests=inference({
            name: [r["guided_minus_baseline"][name]["fitness"] for r in reports]
            for name in comparisons
        }),
        common_protocol=reports[0]["common_protocol"],
        totals={k: sum(r["totals"][k] for r in reports) for k in reports[0]["totals"]},
        failures={
            reason: sum(r["failures"].get(reason, 0) for r in reports)
            for reason in sorted({k for r in reports for k in r["failures"]})
        },
        mean_holdout={
            name: {
                metric: round(mean(r["arms"][name]["judge"][metric] for r in reports), 8)
                for metric in ("fitness", "accuracy", "tokens", "model_calls", "agents")
            }
            for name in reports[0]["arms"]
        },
        fallbacks=sum(r["fallbacks"] for r in reports),
        gated_rounds={
            metric: sum(metric in d["gated"] for d in guided) for metric in ("accuracy", "tokens")
        },
        guided_rounds=len(guided),
        guided_tied_top=sum(p.count(max(p)) > 1 for d in guided if (p := d["predictions"])),
        guided_nonfirst=sum(bool(d["index"]) for d in guided),
        paired_guided_minus=comparisons,
        penalty_scale=sensitivity,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulate", action="store_true", help="Read synthetic reports")
    parser.add_argument("--seeds", nargs="+", type=int, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    root = pilot.RUNS / ("simulation" if args.simulate else "gemini")
    summary = analyse([read(root / str(seed), seed, args.simulate) for seed in args.seeds])
    if args.output:
        pilot.save(args.output, summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
