"""Choose on the select questions, judge on the judge questions: the paid runs.

    python scripts/select_and_judge.py networks                      # list them; nothing spent
    python scripts/select_and_judge.py mutants                       # the search's children of flat
    python scripts/select_and_judge.py measure 2cc4 --suite judge --out DIR --budget 0.40 --go
    python scripts/select_and_judge.py measure 2cc4 --promote Researcher --suite judge ...
    python scripts/select_and_judge.py summary results/headtohead/paid-2026-10

Stages 7 and 8 of the committed runs set ESP_SEARCH_RESULTS=10 (esp/eval/corpus_tool.py);
everything before them used the default of 3. Never compare across the two.

Every network here runs on the configured provider rung for rung (esp/serving.py).
A network is chosen on `meridian-select` (60 questions, one half of the company)
and only then measured on the first 100 judge questions (the other half), so the
questions it is judged on are never the ones it was chosen on.

`measure` measures one network, appending every chunk to <out>/<label>.jsonl as
it lands. The spending threshold is estimated and a batch can exceed it. Run
two networks at the same time, into the same directory, to compare them on the
same hour of the provider. Without --go it prints the plan and spends nothing.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from esp.config import bootstrap, configured_provider  # noqa: E402
from esp.eval import accounting as usage  # noqa: E402
from esp.evolve.headtohead import scorable_rows  # noqa: E402

# The networks themselves live in the package, because the web page and the
# smoke test serve the winner too.
from esp.evolve.paid import (  # noqa: E402
    COMMITTED,
    SEARCH_CHILDREN,
    SEARCH_OPERATORS,
    SEARCH_SEED,
    SEED_HASHES,
    mutants,
    network,
    origin_of,
)

__all__ = ["COMMITTED", "SEARCH_CHILDREN", "SEARCH_OPERATORS", "SEARCH_SEED", "SEED_HASHES",
           "mutants", "network", "origin_of"]


SUITES = ("select", "judge", "judge-plus", "fresh")


def suite_tasks(name: str) -> list:
    """select: S01-S60. judge: J001-J100. judge-plus: P001-P100, the temporal,
    filtered, compare and unanswerable kinds no other set asks. fresh: F01-F40,
    never asked of any network (esp/eval/fresh.py)."""
    from esp.eval.fresh import FRESH
    from esp.eval.judge_plus import JUDGE_PLUS
    from esp.eval.suites import JUDGE, SELECT

    return {"select": SELECT, "judge": JUDGE, "judge-plus": JUDGE_PLUS, "fresh": FRESH}[name]


def contender_for(name: str, label: str | None = None, promote: list[str] | None = None,
                  models: list[str] | None = None, calculator: list[str] | None = None):
    """A named network on the configured provider, with any `promote`d agent
    moved to the top model rung after the move, so it lands on the provider's
    stronger model whatever rung the committed genome had it on.

    `models` assigns a model by name, as AGENT=MODEL, and `calculator` gives an
    agent the calculator tool and tells it to use it. Both are applied last, so
    nothing after them can move a model back to a rung."""
    from esp.evolve import headtohead as h2h
    from esp.genome.definition import MODEL_TIERS
    from esp.serving import measurable

    genome, origin = network(name)
    served = measurable(genome).genome

    def agent_named(agent: str) -> str:
        if agent not in served.agents:
            raise SystemExit(f"{name} has no agent {agent!r}: {sorted(served.agents)}")
        return agent

    for agent in promote or []:
        served.agents[agent_named(agent)].model = MODEL_TIERS[-1]
        origin += f", {agent} on {MODEL_TIERS[-1]}"
    for assignment in models or []:
        agent, _, model = assignment.partition("=")
        if not model.strip():
            raise SystemExit(f"--model takes AGENT=MODEL, not {assignment!r}")
        served.agents[agent_named(agent.strip())].model = model.strip()
        origin += f", {agent.strip()} on {model.strip()}"
    for agent in calculator or []:
        served = served.with_calculator(agent_named(agent))
        origin += f", Calculator on {agent}"
    return h2h.Contender(label or name, served, origin)


def one_network_per_label(rows: list[dict]) -> None:
    """Raise if a label covers two networks.

    The summary groups by label. Measuring 2cc4 and then 2cc4 with a promoted
    Researcher under one label into one --out reported 120 question-runs for a
    60-question set, both networks pooled as one.
    """
    hashes = defaultdict(set)
    for r in rows:
        hashes[r["label"]].add(r["genome_hash"])
    mixed = {label: sorted(found) for label, found in hashes.items() if len(found) > 1}
    if mixed:
        raise ValueError(f"one label, several networks: {mixed}; give each its own --label")


def summarise(rows: list[dict]) -> dict:
    """Per label: accuracy, tokens and dollars per question and per right answer."""
    one_network_per_label(rows)
    by = defaultdict(lambda: {"asked": 0, "right": 0, "tokens": 0, "cost": 0.0,
                              "listed": 0.0, "reported": 0.0, "priced": True,
                              "unfinished": 0, "repeats": set(), "requests": 0,
                              "counted_requests": True})
    for r in scorable_rows(rows):
        n = by[r["label"]]
        if r.get("needs_reconciliation"):
            n["needs_reconciliation"] = True
        n["asked"] += len(r["results"])
        n["right"] += sum(x["correct"] for x in r["results"])
        n["unfinished"] += sum(x["infrastructure"] for x in r["results"])
        n["tokens"] += r["tokens"]
        n["cost"] += r["cost"]
        # "cost" is the larger of the two per chunk, used for budget checks.
        # Comparing networks needs one price source for both, so
        # each is kept on its own as well.
        if "listed_cost" in r and "reported_cost" in r:
            n["listed"] += r["listed_cost"]
            n["reported"] += r["reported_cost"]
        else:
            n["priced"] = False
        n["repeats"].add(r.get("run", 0))
        # Model calls were not recorded before October 2026, so a figure is
        # given only when every chunk under the label has one.
        if "requests" in r:
            n["requests"] += r["requests"]
        else:
            n["counted_requests"] = False
    out = {}
    for label, n in sorted(by.items()):
        if not n["asked"]:
            out[label] = {"question_runs": 0, "correct": 0, "accuracy": None,
                          "cost": round(n["cost"], 4), "needs_reconciliation": True}
            continue
        out[label] = {
            "question_runs": n["asked"], "correct": n["right"], "unfinished": n["unfinished"],
            "accuracy": round(n["right"] / n["asked"], 4),
            "tokens_per_question": round(n["tokens"] / n["asked"]),
            "cost_per_question": round(n["cost"] / n["asked"], 6),
            "tokens_per_correct": round(n["tokens"] / max(n["right"], 1)),
            "cost_per_correct": round(n["cost"] / max(n["right"], 1), 6),
            "cost": round(n["cost"], 4),
        }
        if n.get("needs_reconciliation"):
            out[label]["needs_reconciliation"] = True
        if n["counted_requests"]:
            out[label]["requests_per_question"] = round(n["requests"] / n["asked"], 2)
        if n["priced"]:
            out[label].update({
                "listed_cost_per_question": round(n["listed"] / n["asked"], 6),
                "reported_cost_per_question": round(n["reported"] / n["asked"], 6),
                "listed_cost_per_correct": round(n["listed"] / max(n["right"], 1), 6),
                "reported_cost_per_correct": round(n["reported"] / max(n["right"], 1), 6),
            })
    return out


def paired(rows: list[dict], a: str, b: str) -> dict:
    """Questions each was right on more often, and a two-sided sign test."""
    one_network_per_label(rows)
    seen = defaultdict(lambda: defaultdict(list))
    for r in scorable_rows(rows):
        for x in r["results"]:
            if not x["infrastructure"]:
                seen[x["task_id"]][r["label"]].append(x["correct"])
    better = {a: [], b: []}
    for task_id, s in sorted(seen.items()):
        if a in s and b in s:
            ra, rb = sum(s[a]) / len(s[a]), sum(s[b]) / len(s[b])
            if ra != rb:
                better[a if ra > rb else b].append(task_id)
    n, k = len(better[a]) + len(better[b]), min(len(better[a]), len(better[b]))
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1.0
    return {"better_on": better, "sign_test_p": round(p, 4)}


RESULTS = ROOT / "results"
# The models every paid stage ran on, as the settings that reproduce them.
MEASURED_SETTINGS = ("ESP_PROVIDER=openai ESP_DEFAULT_MODEL=gpt-5.4-nano "
                     "ESP_MODEL_TIERS=gpt-5.4-nano,gpt-5.4-mini")


def measured_hashes(root: Path = RESULTS) -> set[str]:
    """Every genome a committed log under results/ measured.

    A network is named here by what it is (designer, 2cc4), and its genome follows
    the configured models. With only an OpenAI key set, the provider's default
    ladder is gpt-5.4-mini and gpt-5.5, so `measure designer` built a network no
    committed run had measured, under the label of one that had, at four times
    the price, and only the budget check stopped it.
    """
    found: set[str] = set()
    for path in root.rglob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                found.add(json.loads(line).get("genome_hash") or "")
            except (json.JSONDecodeError, AttributeError):
                continue
    found.discard("")
    return found


def unmeasured(contender) -> str:
    """Why this network is not one the committed logs measured, or "" when it is."""
    if contender.genome_hash in measured_hashes():
        return ""
    models = ", ".join(f"{agent} {model}" for agent, model in contender.models().items())
    return (f"{contender.label} {contender.genome_hash} ({models}) is not a network any "
            f"committed log measured. To repeat a committed run, set {MEASURED_SETTINGS}; "
            "to measure this network anyway, pass --new-network.")


def load_rows(directory: Path) -> list[dict]:
    """Every chunk under a directory; a subdirectory per independent run."""
    from esp.evolve.headtohead import check_manifest_rows, read_rows

    rows = []
    stage = None
    for path in sorted(directory.rglob("*.jsonl")):
        chunks = read_rows(path)
        if not chunks:
            continue
        manifest = path.with_suffix(".manifest.json")
        if path.name == "runs.jsonl" and not manifest.exists():
            manifest = path.with_name("run-manifest.json")
        # Historical stages predate manifests. Replay those on their own.
        identity = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
        if identity.get("schema") == 2 or any("manifest_id" in r for r in chunks):
            check_manifest_rows(identity, chunks)
        settings = {k: v for k, v in identity.items() if k != "networks"}
        if stage is not None and settings != stage:
            raise ValueError(f"{directory} contains incompatible run manifests")
        stage = settings
        run = path.parent.name
        rows += [{**usage.normalised(row), "run": run} for row in chunks]
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("networks")
    sub.add_parser("mutants")
    m = sub.add_parser("measure")
    m.add_argument("network", help="designer, a committed name, a hash, or a child's hash prefix")
    m.add_argument("--label", default=None)
    m.add_argument("--suite", choices=SUITES, default="select")
    m.add_argument("--promote", action="append", default=[], metavar="AGENT",
                   help="run this agent on the top model rung; repeat for more")
    m.add_argument("--model", action="append", default=[], metavar="AGENT=MODEL",
                   help="run this agent on this model; repeat for more")
    m.add_argument("--calculator", action="append", default=[], metavar="AGENT",
                   help="give this agent the calculator tool; repeat for more")
    m.add_argument("--repeats", type=int, default=1)
    m.add_argument("--budget", type=float, default=0.40,
                   help="estimated dollar threshold checked before each batch")
    m.add_argument("--out", required=True)
    m.add_argument("--go", action="store_true", help="spend: ask the provider")
    m.add_argument("--new-network", action="store_true",
                   help="spend on a network no committed log measured")
    s = sub.add_parser("summary")
    s.add_argument("directory")
    s.add_argument("--pair", nargs=2, action="append", default=[], metavar=("A", "B"),
                   help="also compare these two labels in any stage with more than two")
    args = parser.parse_args(argv)
    if args.command == "measure":
        if not math.isfinite(args.budget) or args.budget < 0:
            parser.error("--budget must be a finite, nonnegative dollar amount")
        if args.repeats < 1:
            parser.error("--repeats must be positive")

    os.environ.setdefault("ESP_PIN_MODELS", "1")
    bootstrap()

    if args.command == "summary":
        root = Path(args.directory)
        report = {}
        for stage in sorted(p for p in root.iterdir() if p.is_dir()):
            try:
                rows = load_rows(stage)
            except (ValueError, OSError) as exc:
                print(f"stopping: {exc}", file=sys.stderr)
                return 1
            labels = sorted({r["label"] for r in rows})
            report[stage.name] = {"networks": summarise(rows)}
            if len(labels) == 2:
                report[stage.name]["paired"] = paired(rows, *labels)
            for a, b in args.pair:
                if len(labels) > 2 and {a, b} <= set(labels):
                    two = [r for r in rows if r["label"] in (a, b)]
                    report[stage.name].setdefault("pairs", {})[f"{a} vs {b}"] = paired(two, a, b)
        print(json.dumps(report, indent=2))
        return 0

    from esp.serving import measurable

    if args.command == "networks":
        for name in ["designer", *COMMITTED]:
            genome, origin = network(name)
            served = measurable(genome).genome
            print(f"{name:12} {served.genome_hash()}  {origin}")
        return 0
    if args.command == "mutants":
        for genome_hash, (op, genome) in mutants().items():
            shape = {n: (a.can_search, a.tools) for n, a in sorted(genome.agents.items())}
            print(f"{genome_hash}  {op:14} {shape}")
        return 0

    from esp.evolve import headtohead as h2h

    contender = contender_for(args.network, args.label, args.promote, args.model,
                              args.calculator)
    origin = contender.origin
    plan = h2h.Plan(suite_tasks(args.suite), args.repeats, args.budget, [contender])
    print(f"{contender.label}: {contender.genome_hash}  {origin}")
    print(plan.describe())
    why_new = unmeasured(contender)
    if why_new:
        print(f"\n{why_new}")
        if args.go and not args.new_network:
            print("refused: nothing spent.")
            return 1
    if not args.go:
        print("\nplan only: nothing spent. --go measures.")
        return 0
    log = h2h.Log(Path(args.out) / f"{contender.label}.jsonl")
    try:
        log.bind(plan, log.path.with_suffix(".manifest.json"), args.suite, configured_provider())
    except (ValueError, OSError) as exc:
        print(f"stopping: {exc}", file=sys.stderr)
        return 1
    why = h2h.run(plan, h2h.live_measure, log)
    print(f"\nstopped: {why}")
    print(h2h.render(h2h.summarise(log, plan)))
    return 0 if why == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
