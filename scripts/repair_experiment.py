"""Reproduce the offline failure-directed repair experiment. No credentials required."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from esp.eval.counterfactual import check_worlds  # noqa: E402
from esp.repair.archive import benchmark  # noqa: E402
from esp.repair.replay import replay  # noqa: E402


def report(data):
    print("Offline replay. New network calls:", data["new_network_calls"])
    for name, row in data["replay"].items():
        print(f"{name} | {row['test_runs']} historical Fresh replies | "
              f"original {row['original']['right']} | directed {row['directed']['right']} | "
              f"random mean {row['random_mean']:.2f} | always {row['always']['right']}")
        print("  Judge proposals:", row["directed"]["history"])
    if "archive" in data:
        study = data["archive"]
        print("Separate archive, token cap per search:", study["token_cap"],
              "| complete tasks:", study["tasks"], "| excluded:", study["excluded"])
        for arm, stats in study["summary"].items():
            print(arm, stats)
        print("Designer-answered sensitivity:", data["sensitivity"]["summary"])
        print("Standalone verifier:", data["counterfactual"])


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=["repair", "benchmark", "report", "counterfactual"])
    cli.add_argument("--out", type=Path, default=ROOT / "results" / "repair" / "summary.json")
    cli.add_argument("--seeds", type=int, default=20)
    cli.add_argument("--budget", type=int, choices=range(4), default=2,
                     help="output policy proposals per search")
    cli.add_argument("--token-cap", type=int, default=960_000, help="archive token reservation")
    args = cli.parse_args(argv)
    if args.mode == "counterfactual":
        result = check_worlds()
        print(json.dumps(result, indent=2))
        return int(bool(result["failed"]))
    if args.mode == "report":
        data = json.loads(args.out.read_text(encoding="utf-8"))
    else:
        data = {"new_network_calls": 0, "replay": replay(budget=args.budget, seeds=args.seeds)}
        if args.mode == "benchmark":
            data["counterfactual"] = check_worlds()
            data["archive"] = benchmark(token_cap=args.token_cap, seeds=args.seeds)
            data["sensitivity"] = benchmark(token_cap=args.token_cap, seeds=args.seeds,
                                            cohort="designer_answered")
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report(data)
    return int(bool(data.get("counterfactual", {}).get("failed")))


if __name__ == "__main__":
    raise SystemExit(main())
