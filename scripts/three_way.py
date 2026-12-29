"""Equal evaluation budgets for random search, mutation and guided mutation."""

import argparse
import hashlib
import json
import os
import random
import time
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
from esp.eval.tasks import BENCHMARK_PROTOCOL, benchmark_grade
from esp.eval.world import build_world, documents
from esp.evolve.loop import scalarise
from esp.evolve.pool import breed
from esp.genome.definition import Genome
from esp.genome.mutations import OPERATORS, InvalidMutant, check, mutate
from esp.genome.seeds import designer_shaped, solo
from esp.service.file_lock import FileLock
from esp.serving import retarget
from scripts.gemini_pairs import MODEL, ROOT
from scripts.selection_ablation import pick

RUNS = ROOT / "runs/three-way-v2"
DEFAULT_LIMITS = dict(attempts=320, model_calls=3000, tokens=4000000)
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
    return dict(
        grading=BENCHMARK_PROTOCOL,
        seed=seed,
        live=live,
        model=MODEL,
        width=10,
        code=hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest(),
        corpus=hashlib.sha256(
            json.dumps(documents(build_world()), sort_keys=True).encode()
        ).hexdigest(),
        tasks=[asdict(t) for t in SEARCH + HOLDOUT],
    )


def simulate(genome, task):
    digest = genome.genome_hash()
    result = SimulatedProvider([genome])(digest + ".hocon", [task])
    return dict(
        genome_hash=digest,
        answer=task.answer if result.results[0].correct else "",
        tokens=result.tokens,
        model_calls=0,
        model=MODEL,
        provider="simulation",
    )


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


def checksum(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def checkpoint(path, identity, value=None):
    if value is not None:
        save(path, dict(data=value, checksum=checksum([identity, path.name, value])))
        return value
    record = json.loads(path.read_text("utf8"))
    if record.get("checksum") != checksum([identity, path.name, record.get("data")]):
        raise SystemExit(f"Checkpoint mismatch: {path.name}")
    return record["data"]


def run(folder, seed, ask, live, limits=None):
    folder.mkdir(parents=True, exist_ok=True)
    starts = initial(seed)
    limits = DEFAULT_LIMITS if limits is None else limits
    controls = {"designer": canonical(designer_shaped()), "solo": canonical(solo())}
    config = protocol(seed, live)
    config.update(
        starts=[g.canonical() for g in starts],
        limits=limits,
        controls={k: g.genome_hash() for k, g in controls.items()},
    )
    manifest = folder / "protocol.json"
    if manifest.exists():
        if checksum(json.loads(manifest.read_text("utf8"))) != checksum(config):
            raise SystemExit("Changed protocol. Restore the original checkout or use a new seed.")
    else:
        if list(folder.glob("*.json")):
            raise SystemExit("Missing protocol")
        save(manifest, config)

    identity = checksum(config)
    totals = dict(responses=0, model_calls=0, tokens=0, attempts=0)
    responses = {}
    failures = {}

    def account(row):
        totals["attempts"] += 1
        if row.get("failure"):
            name = row["failure"]
            failures[name] = failures.get(name, 0) + 1
            return
        if (
            row.get("model") != MODEL
            or row.get("provider") != ("gemini" if live else "simulation")
            or not isinstance(row.get("answer"), str)
            or (live and not row["answer"].strip())
            or type(row.get("tokens")) is not int
            or row["tokens"] <= 0
            or type(row.get("model_calls")) is not int
            or row["model_calls"] < int(live)
        ):
            raise SystemExit("Response mismatch")
        pair = (row["genome_hash"], row["task_id"])
        if pair in responses:
            raise SystemExit("Duplicate response")
        responses[pair] = row
        totals["responses"] += 1
        for metric in ("model_calls", "tokens"):
            totals[metric] += row[metric]

    for i, path in enumerate(sorted(folder.glob("attempt-*.json"))):
        if path.name != f"attempt-{i:06}.json":
            raise SystemExit("Missing attempt checkpoint")
        account(checkpoint(path, identity))

    def request(g, task):
        digest = g.genome_hash()
        if (digest, task.task_id) in responses:
            return
        for metric, limit in limits.items():
            if totals[metric] >= limit:
                raise SystemExit(f"Reached {metric} limit")
        path = folder / f"attempt-{totals['attempts']:06}.json"
        pair = dict(genome_hash=digest, task_id=task.task_id)
        checkpoint(path, identity, dict(pair, failure="interrupted"))
        try:
            result = ask(g, task)
        except Exception:
            checkpoint(path, identity, dict(pair, failure="worker_error"))
            raise SystemExit("Stopped: worker error") from None
        if result.get("status"):
            reason = result.get("reason", result["status"])
            if reason == "timeout":
                reason = "time_limit"
            if reason not in (
                "quota",
                "rate_limit",
                "step_limit",
                "time_limit",
                "agent_exception",
                "invalid_usage_or_answer",
                "provider_error",
            ):
                reason = "provider_error"
            checkpoint(path, identity, dict(pair, failure=reason, ended_at=time.time()))
            raise SystemExit(f"Stopped: {reason}. Saved successes are reusable.")
        row = {k: result.get(k) for k in ("tokens", "model_calls", "model", "answer", "provider")}
        row.update(pair)
        if result.get("genome_hash") != digest:
            checkpoint(path, identity, dict(pair, failure="mismatch"))
            raise SystemExit("Response mismatch")
        try:
            account(row)
        except SystemExit:
            checkpoint(path, identity, dict(pair, failure="invalid_response"))
            raise
        checkpoint(path, identity, row)

    def measure(genomes, tasks, offset):
        # Rotate first exposure and reverse within alternating task blocks.
        n = len(genomes)
        for j, task in enumerate(tasks):
            shift = (seed + offset + j // 2) % n
            order = genomes[shift:] + genomes[:shift]
            for g in order[::-1] if j % 2 else order:
                request(g, task)
        batch = []
        for g in genomes:
            rows = [responses[g.genome_hash(), task.task_id] for task in tasks]
            scores = {
                t.task_id: benchmark_grade(t, r["answer"]) for t, r in zip(tasks, rows, strict=True)
            }
            accuracy = sum(scores.values()) / len(tasks)
            tokens = sum(r["tokens"] for r in rows)
            agents = len(g.reachable())
            batch.append(
                SimpleNamespace(
                    genome=g,
                    correct=scores,
                    accuracy=accuracy,
                    tokens=tokens,
                    model_calls=sum(r["model_calls"] for r in rows),
                    agents=agents,
                    fitness=scalarise(accuracy, tokens, agents),
                )
            )
        return batch

    baseline = measure(starts, SEARCH, 0)
    histories = {arm: baseline.copy() for arm in ARMS}
    decisions = []
    for step in range(4):
        round_seed = seed * 10 + step
        selected = []
        for arm, history in histories.items():
            path = folder / f"choice-{step}-{arm}.json"
            candidates = proposals(history, round_seed, arm == "random")
            context = dict(
                arm=arm,
                step=step,
                candidates=[c.genome.genome_hash() for c in candidates],
                training=[[r.genome.genome_hash(), r.accuracy, r.tokens] for r in history],
            )
            if not path.exists():
                index, gated, predictions = 0, [], None
                if arm == "guided":
                    index, gated, model = pick(history, candidates, "measured", round_seed)
                    if model is not None and index is not None:
                        predictions = model.predict([c.genome for c in candidates]).tolist()
                choice = candidates[index or 0].genome
                checkpoint(
                    path,
                    identity,
                    dict(
                        context,
                        fallback=index is None,
                        gated=list(gated),
                        digest=choice.genome_hash(),
                        predictions=predictions,
                        index=index,
                    ),
                )
            decision = checkpoint(path, identity)
            if any(decision.get(k) != v for k, v in context.items()):
                raise SystemExit("Decision mismatch")
            g = candidates[decision["index"] or 0].genome
            if g.genome_hash() != decision["digest"]:
                raise SystemExit("Decision mismatch")
            selected.append(g)
            decisions.append(decision)
        for history, record in zip(
            histories.values(), measure(selected, SEARCH, step), strict=True
        ):
            history.append(record)

    winners = {k: max(v, key=lambda r: r.fitness) for k, v in histories.items()}
    finalists = {k: v.genome for k, v in winners.items()} | controls
    arms = {}
    search_records = {}

    def metrics(r):
        return {k: v for k, v in vars(r).items() if k != "genome"}

    for name, judged in zip(finalists, measure(list(finalists.values()), HOLDOUT, 0), strict=True):
        arm = dict(winner=judged.genome.genome_hash(), judge=metrics(judged))
        if name in histories:
            arm.update(
                search=[r.genome.genome_hash() for r in histories[name]],
                search_fitness=winners[name].fitness,
            )
            search_records.update({r.genome.genome_hash(): metrics(r) for r in histories[name]})
        arms[name] = arm
    report = dict(
        seed=seed,
        simulated=not live,
        totals=totals,
        failures=failures,
        arms=arms,
        protocol=identity,
        code=config["code"],
        grading=BENCHMARK_PROTOCOL,
        initial=[r.genome.genome_hash() for r in baseline],
        search_records=search_records,
        decisions=decisions,
        fallbacks=sum(d["fallback"] for d in decisions),
    )
    guided = arms["guided"]["judge"]
    report["guided_minus_baseline"] = {
        arm: {
            metric: guided[metric] - v["judge"][metric]
            for metric in ("fitness", "accuracy", "tokens", "model_calls")
        }
        for arm, v in arms.items()
        if arm != "guided"
    }
    report["checksum"] = checksum(report)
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
    for name, option in zip(DEFAULT_LIMITS, ("attempts", "calls", "tokens"), strict=True):
        parser.add_argument("--max-" + option, type=int, dest=name, default=DEFAULT_LIMITS[name])
    args = parser.parse_args(argv)
    limits = {name: getattr(args, name) for name in DEFAULT_LIMITS}
    if min(limits.values()) <= 0:
        parser.error("Limits must be positive")
    if args.live != args.free_tier_confirmed:
        parser.error("Live execution requires both --live and --free-tier-confirmed")
    if not 0 <= args.seed <= 400_000_000:
        parser.error("Seed must be between 0 and 400000000")
    kind = "simulation" if args.simulate else "gemini"
    folder = RUNS / kind / str(args.seed)
    if args.status:
        print("Saved attempts:", len(list(folder.glob("attempt-*.json"))))
        report = folder / "report.json"
        if report.exists():
            print(report.read_text("utf8"))
        else:
            print("No completed report")
        return
    if not (args.live or args.simulate):
        print(
            "Plan only. 8 shared starts + 4 evaluations per arm on 10 questions; "
            "3 finalists plus Designer and solo on 20 held-out questions. Max 300 responses."
        )
        return
    if byok.PROVIDERS["gemini"][1] != MODEL:
        parser.error("Gemini model changed")
    key = None

    def live_request(genome, task):
        nonlocal key
        if key is None:
            key = getpass("Gemini key for a billing-disabled project: ").strip()
            if not key or key_problem(key, "GOOGLE_API_KEY") or byok.mismatched_key("gemini", key):
                raise SystemExit("Invalid Gemini key")
        row = byok.ask(
            "gemini", key, genome.genome_hash(), task.question, candidate=genome.canonical()
        )
        if key in json.dumps(row):
            raise SystemExit("Rejected unsafe worker response")
        return row

    with FileLock(folder / "run.lock"):
        report = run(folder, args.seed, live_request if args.live else simulate, args.live, limits)
    print(json.dumps(report, indent=2))
    print("Report:", folder / "report.json")


if __name__ == "__main__":
    main()
