"""Equal evaluation budgets for random search, mutation and guided mutation."""
import argparse
import hashlib
import json
import os
import random
from dataclasses import asdict
from getpass import getpass
from pathlib import Path
from types import SimpleNamespace

if __name__ == "__main__":
    os.environ["ESP_NO_DOTENV"] = "1"

from apps.web import byok
from esp.config import key_problem
from esp.eval.rehearsal import SimulatedProvider
from esp.eval.suites import JUDGE, SELECT
from esp.eval.tasks import grade
from esp.eval.world import build_world, documents
from esp.evolve.loop import scalarise
from esp.evolve.pool import breed
from esp.genome.definition import Genome
from esp.genome.mutations import OPERATORS, InvalidMutant, check, mutate
from esp.service.file_lock import FileLock
from esp.serving import retarget
from scripts.gemini_pairs import MODEL, ROOT
from scripts.selection_ablation import pick

RUNS = ROOT / "runs/three-way-v1"
SEARCH, HOLDOUT = SELECT[:10], JUDGE[:20]
ARMS = ("random", "evolution", "guided")
OPS = sorted(set(OPERATORS) - {"reassign_model"})


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf8")
    tmp.replace(path)


def protocol(seed, live):
    files = [Path(__file__), Path(byok.__file__), ROOT / "scripts/selection_ablation.py"]
    files.extend(sorted((ROOT / "esp").rglob("*.py")))
    files.append(ROOT / "requirements.lock")
    return dict(seed=seed, live=live, model=MODEL, width=10,
                code=hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest(),
                corpus=hashlib.sha256(json.dumps(documents(build_world()),
                                                 sort_keys=True).encode()).hexdigest(),
                tasks=[asdict(t) for t in SEARCH + HOLDOUT])


def simulate(genome, task):
    digest = genome.genome_hash()
    result = SimulatedProvider([genome])(digest + ".hocon", [task])
    return dict(genome_hash=digest, answer=task.answer if result.results[0].correct else "",
                tokens=result.tokens, model_calls=0, model=MODEL, provider="simulation")


def canonical(g):
    g = Genome.from_canonical(retarget(g, MODEL, MODEL).canonical())
    check(g)
    return g


def initial(seed):
    unique = {}
    for genome in breed(32, seed):
        g = canonical(genome)
        unique[g.genome_hash()] = g
        if len(unique) == 8:
            return list(unique.values())
    raise ValueError("Not enough distinct starting networks")


def proposals(history, seed, blind):
    rng = random.Random(seed)
    seen = {r.genome.genome_hash() for r in history}
    batch = {}
    if blind:
        # Sample without replacement from a fresh random pool, ignoring all scores.
        for g in breed(40, seed):
            child = canonical(g)
            if child.genome_hash() not in seen:
                batch[child.genome_hash()] = child
        blind_pool = list(batch.values())
        rng.shuffle(blind_pool)
        if not blind_pool:
            raise SystemExit("No distinct random candidates")
        return [SimpleNamespace(genome=g) for g in blind_pool[:12]]
    # Small networks can exhaust their viable one-step mutations. Both
    # evolutionary arms then expand the next-best parent in the same order.
    for source in sorted(history, key=lambda r: -r.fitness):
        for _ in range(100):
            try:
                child, _ = mutate(source.genome, rng, operators=OPS)
                child = canonical(child)
            except InvalidMutant:
                continue
            if child.genome_hash() not in seen:
                batch[child.genome_hash()] = child
            if len(batch) == 12:
                return [SimpleNamespace(genome=g) for g in batch.values()]
    if not batch:
        raise SystemExit("No viable new mutations")
    return [SimpleNamespace(genome=g) for g in batch.values()]


def run(folder, seed, ask, live):
    folder.mkdir(parents=True, exist_ok=True)
    starts = initial(seed)
    config = protocol(seed, live)
    config["starts"] = [g.canonical() for g in starts]
    manifest = folder / "protocol.json"
    if manifest.exists():
        if json.loads(manifest.read_text("utf8")) != json.loads(json.dumps(config)):
            raise SystemExit("Changed protocol. Restore the original checkout or use a new seed.")
    else:
        if list(folder.glob("*.json")):
            raise SystemExit("Missing protocol")
        save(manifest, config)

    totals = dict(responses=0, model_calls=0, tokens=0)
    measured = {}

    def measure(g, tasks):
        digest = g.genome_hash()
        cache_key = (digest, tasks[0].task_id)
        if cache_key in measured:
            return measured[cache_key]
        scores = {}
        tokens = calls = 0
        for task in tasks:
            path = folder / f"answer-{digest}-{task.task_id}.json"
            if path.exists():
                row = json.loads(path.read_text("utf8"))
            else:
                print("Evaluating", digest, task.task_id, flush=True)
                row = ask(g, task)
                if row.get("status"):
                    reason = row.get("reason", row["status"])
                    with (folder / "failures.log").open("a", encoding="utf8") as stream:
                        print(digest, task.task_id, reason, file=stream)
                    raise SystemExit(f"Stopped: {reason}. Saved successes are reusable.")
                row["task_id"] = task.task_id
            if (row["genome_hash"] != digest or row["model"] != MODEL
                    or row["task_id"] != task.task_id
                    or row["provider"] != ("gemini" if live else "simulation")
                    or (live and (not row["answer"].strip() or row["model_calls"] <= 0
                                  or row["tokens"] <= 0))):
                raise SystemExit("Response mismatch")
            if not path.exists():
                save(path, row)
            scores[task.task_id] = grade(task, row["answer"])
            tokens += row["tokens"]
            calls += row["model_calls"]
        accuracy = sum(scores.values()) / len(scores)
        result = SimpleNamespace(genome=g, correct=scores, accuracy=accuracy, tokens=tokens,
                                 model_calls=calls,
                                 fitness=scalarise(accuracy, tokens, len(g.reachable())))
        measured[cache_key] = result
        totals["responses"] += len(scores)
        totals["model_calls"] += calls
        totals["tokens"] += tokens
        return result

    baseline = [measure(g, SEARCH) for g in starts]
    histories = {arm: baseline.copy() for arm in ARMS}
    decisions = []
    for step in range(4):
        round_seed = seed * 10 + step
        for arm, history in histories.items():
            path = folder / f"choice-{step}-{arm}.json"
            if not path.exists():
                candidates = proposals(history, round_seed, arm == "random")
                index, gated = 0, []
                if arm == "guided":
                    index, gated, _ = pick(history, candidates, "measured", round_seed)
                choice = candidates[index or 0].genome
                save(path, dict(arm=arm, step=step, fallback=index is None, gated=list(gated),
                                genome=choice.canonical(), digest=choice.genome_hash(),
                                candidates=[c.genome.genome_hash() for c in candidates]))
            decision = json.loads(path.read_text("utf8"))
            g = Genome.from_canonical(decision["genome"])
            check(g)
            if (decision["digest"] != g.genome_hash() or decision["arm"] != arm
                    or decision["step"] != step or g.genome_hash() not in decision["candidates"]
                    or any(r.genome.genome_hash() == g.genome_hash() for r in history)):
                raise SystemExit("Decision mismatch")
            decisions.append(decision)
            history.append(measure(g, SEARCH))

    winners = {k: max(v, key=lambda r: r.fitness) for k, v in histories.items()}
    arms = {}
    for arm, best in winners.items():
        judged = vars(measure(best.genome, HOLDOUT)).copy()
        judged.pop("genome")
        arms[arm] = dict(search=[r.genome.genome_hash() for r in histories[arm]],
                         winner=best.genome.genome_hash(), search_fitness=best.fitness,
                         judge=judged)
    report = dict(seed=seed, simulated=not live, totals=totals, arms=arms,
                  initial=[r.genome.genome_hash() for r in baseline],
                  fallbacks=sum(d["fallback"] for d in decisions))
    guided = arms["guided"]["judge"]
    report["guided_minus_baseline"] = {
        arm: {metric: guided[metric] - arms[arm]["judge"][metric]
              for metric in ("fitness", "accuracy", "tokens", "model_calls")}
        for arm in ("random", "evolution")
    }
    save(folder / "report.json", report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--simulate", action="store_true")
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--status", action="store_true", help="Inspect live checkpoints offline")
    parser.add_argument("--free-tier-confirmed", action="store_true")
    args = parser.parse_args(argv)
    if args.live != args.free_tier_confirmed:
        parser.error("Live execution requires both --live and --free-tier-confirmed")
    if not 0 <= args.seed <= 400_000_000:
        parser.error("Seed must be between 0 and 400000000")
    kind = "simulation" if args.simulate else "gemini"
    folder = RUNS / kind / str(args.seed)
    if args.status:
        print("Saved responses:", len(list(folder.glob("answer-*.json"))))
        report = folder / "report.json"
        if report.exists():
            print(report.read_text("utf8"))
        else:
            print("No completed report")
        return
    if not (args.live or args.simulate):
        print("Plan only. 8 shared starts + 4 evaluations per arm on 10 questions; "
              "3 finalists on 20 separate questions. Up to 260 distinct responses.")
        return
    if byok.PROVIDERS["gemini"][1] != MODEL:
        parser.error("Gemini model changed")
    key = None

    def live_request(genome, task):
        nonlocal key
        if key is None:
            key = getpass("Gemini key for a billing-disabled project: ").strip()
            if (not key or key_problem(key, "GOOGLE_API_KEY")
                    or byok.mismatched_key("gemini", key)):
                raise SystemExit("Invalid Gemini key")
        row = byok.ask("gemini", key, genome.genome_hash(), task.question,
                       candidate=genome.canonical())
        if key in json.dumps(row):
            raise SystemExit("Rejected unsafe worker response")
        return row

    with FileLock(folder / "run.lock"):
        report = run(folder, args.seed, live_request if args.live else simulate, args.live)
    print(json.dumps(report, indent=2))
    print("Report:", folder / "report.json")


if __name__ == "__main__":
    main()
