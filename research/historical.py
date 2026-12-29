"""Independent Milestone M1 reproduction and audit script for ESP-09.

Reproduces:
1. Simulated three-way search (seeds 42, 43, 44) into `research/esp09/repro_runs/`
   (never touching `runs/three-way-v2/`), plus counterfactual decision-trace audit
   across all proposed candidates in `research/esp09/decision-traces.jsonl`.
2. Offline surrogate search reproduction on `tests/fixtures/cache/` (N=12, pool=200).
3. Grading and missingness audit joining `docs/answer-audit.json` (114 rows) and
   `results/verification/holdout/gemini-pairs-2026-12-16.json` (83 saved, 7 stops,
   31 gaps) into `research/esp09/grading-audit.csv`.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean, stdev
from types import SimpleNamespace

import numpy as np

from esp.eval import measurements
from esp.eval.rehearsal import SimulatedProvider
from esp.eval.suites import JUDGE, SELECT
from esp.eval.tasks import BENCHMARK_PROTOCOL, benchmark_grade
from esp.eval.world import build_world, documents
from esp.evolve.loop import scalarise
from esp.evolve.pool import breed
from esp.genome.definition import Genome
from esp.genome.mutations import OPERATORS, InvalidMutant, check, mutate
from esp.genome.seeds import designer_shaped, solo
from esp.serving import retarget
from esp.surrogate.outcomes import NULL_TRIALS, Outcome, OutcomeSurrogate

ROOT = Path(__file__).resolve().parent.parent
OUT_ROOT = ROOT / "research" / "esp09"
REPRO_RUNS = OUT_ROOT / "repro_runs"

MODEL = "gemini-3.5-flash-lite"
SEARCH = SELECT[:10]
HOLDOUT = JUDGE[:20]
ARMS = ("random", "evolution", "guided")
OPS = sorted(set(OPERATORS) - {"reassign_model"})
SEEDS = (42, 43, 44)


def _save_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def _checksum(data: object) -> str:
    blob = json.dumps(data, sort_keys=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _canonical(genome: Genome) -> Genome:
    rebuilt = Genome.from_canonical(retarget(genome, MODEL, MODEL).canonical())
    check(rebuilt)
    return rebuilt


def _initial_starts(seed: int) -> list[Genome]:
    unique: dict[str, Genome] = {}
    for genome in breed(32, seed):
        canonical_genome = _canonical(genome)
        unique[canonical_genome.genome_hash()] = canonical_genome
        if len(unique) == 8:
            return list(unique.values())
    raise ValueError("Not enough distinct starting networks")


def _proposals_with_audit(
    history: list[SimpleNamespace], seed: int, blind: bool
) -> tuple[list[SimpleNamespace], list[dict[str, str]]]:
    """Generate 12 proposals identically to `three_way.py`, recording skipped rejections."""
    rng = random.Random(seed)
    seen = {r.genome.genome_hash() for r in history}
    batch: dict[str, Genome] = {}
    skipped: list[dict[str, str]] = []

    if blind:
        for genome in breed(40, seed):
            child = _canonical(genome)
            digest = child.genome_hash()
            if digest in seen or digest in batch:
                skipped.append({"genome_hash": digest, "reason": "duplicate"})
                continue
            batch[digest] = child
        blind_pool = list(batch.values())
        rng.shuffle(blind_pool)
        selected = blind_pool[:12]
        for extra in blind_pool[12:]:
            skipped.append({"genome_hash": extra.genome_hash(), "reason": "budget-excluded"})
        return [SimpleNamespace(genome=g) for g in selected], skipped

    for source in sorted(history, key=lambda r: -r.fitness):
        for _ in range(100):
            try:
                child, op = mutate(source.genome, rng, operators=OPS)
                child = _canonical(child)
            except InvalidMutant as exc:
                skipped.append({"genome_hash": "", "reason": "invalid", "detail": str(exc)})
                continue
            digest = child.genome_hash()
            if digest in seen or digest in batch:
                skipped.append({"genome_hash": digest, "reason": "duplicate", "operator": op})
                continue
            batch[digest] = child
            if len(batch) == 12:
                return [SimpleNamespace(genome=g) for g in batch.values()], skipped
    return [SimpleNamespace(genome=g) for g in batch.values()], skipped


def _simulate_task(genome: Genome, task) -> dict:
    digest = genome.genome_hash()
    result = SimulatedProvider([genome])(digest + ".hocon", [task])
    return {
        "genome_hash": digest,
        "answer": task.answer if result.results[0].correct else "",
        "tokens": result.tokens,
        "model_calls": 0,
        "model": MODEL,
        "provider": "simulation",
    }


def _pick_guided(
    history: list[SimpleNamespace], candidates: list[SimpleNamespace], seed: int
) -> tuple[int | None, list[str], OutcomeSurrogate, object]:
    genomes = [r.genome for r in history]
    outcomes = [Outcome(accuracy=r.accuracy, tokens=r.tokens) for r in history]
    surrogate = OutcomeSurrogate(seed=seed)
    quality = surrogate.report_quality(genomes, outcomes, seed=seed, null_trials=NULL_TRIALS)
    gated = quality.gated_outcomes()
    surrogate.fit(genomes, outcomes, gated=gated)
    if not surrogate.ranks():
        return None, gated, surrogate, quality
    preds = surrogate.predict([c.genome for c in candidates])
    return int(np.argmax(preds)), gated, surrogate, quality


def _evaluate_candidate_set(genomes: list[Genome], tasks: list) -> dict[str, SimpleNamespace]:
    out: dict[str, SimpleNamespace] = {}
    for genome in genomes:
        digest = genome.genome_hash()
        if digest in out:
            continue
        rows = [_simulate_task(genome, t) for t in tasks]
        correct = {
            t.task_id: benchmark_grade(t, r["answer"])
            for t, r in zip(tasks, rows, strict=True)
        }
        accuracy = sum(correct.values()) / len(tasks)
        tokens = sum(r["tokens"] for r in rows)
        agents = len(genome.reachable())
        out[digest] = SimpleNamespace(
            genome=genome,
            correct=correct,
            accuracy=accuracy,
            tokens=tokens,
            model_calls=0,
            agents=agents,
            fitness=scalarise(accuracy, tokens, agents),
        )
    return out


def run_three_way_simulation(
    seeds: tuple[int, ...] = SEEDS, out_dir: Path = REPRO_RUNS
) -> tuple[dict, list[dict]]:
    """Run deterministic three-way simulation into `out_dir` and emit trace records."""
    corpus_hash = hashlib.sha256(
        json.dumps(documents(build_world()), sort_keys=True).encode("utf-8")
    ).hexdigest()
    controls = {"designer": _canonical(designer_shaped()), "solo": _canonical(solo())}
    reports: list[dict] = []
    traces: list[dict] = []

    for seed in seeds:
        seed_dir = out_dir / "simulation" / str(seed)
        seed_dir.mkdir(parents=True, exist_ok=True)
        starts = _initial_starts(seed)
        totals = {"responses": 0, "model_calls": 0, "tokens": 0, "attempts": 0}
        responses: dict[tuple[str, str], dict] = {}

        def measure(
            genomes: list[Genome],
            tasks: list,
            offset: int,
            *,
            seed: int = seed,
            totals: dict[str, int] = totals,
            responses: dict[tuple[str, str], dict] = responses,
        ) -> list[SimpleNamespace]:
            n = len(genomes)
            for j, task in enumerate(tasks):
                shift = (seed + offset + j // 2) % n
                order = genomes[shift:] + genomes[:shift]
                for g in (order[::-1] if j % 2 else order):
                    pair = (g.genome_hash(), task.task_id)
                    if pair not in responses:
                        row = _simulate_task(g, task)
                        responses[pair] = row
                        totals["attempts"] += 1
                        totals["responses"] += 1
                        totals["tokens"] += row["tokens"]
            batch = []
            for g in genomes:
                rows = [responses[(g.genome_hash(), t.task_id)] for t in tasks]
                correct = {
                    t.task_id: benchmark_grade(t, r["answer"])
                    for t, r in zip(tasks, rows, strict=True)
                }
                acc = sum(correct.values()) / len(tasks)
                tok = sum(r["tokens"] for r in rows)
                ag = len(g.reachable())
                batch.append(
                    SimpleNamespace(
                        genome=g,
                        correct=correct,
                        accuracy=acc,
                        tokens=tok,
                        model_calls=0,
                        agents=ag,
                        fitness=scalarise(acc, tok, ag),
                    )
                )
            return batch

        baseline = measure(starts, SEARCH, 0)
        histories = {arm: baseline.copy() for arm in ARMS}
        decisions: list[dict] = []

        for step in range(4):
            round_seed = seed * 10 + step
            selected: list[Genome] = []
            for arm, history in histories.items():
                candidates, skipped = _proposals_with_audit(history, round_seed, arm == "random")
                index: int | None = 0
                gated: list[str] = []
                predictions: list[float] | None = None
                outcome_preds: dict[str, list[float]] | None = None
                quality_record: dict | None = None

                if arm == "guided":
                    index, gated, model, quality = _pick_guided(history, candidates, round_seed)
                    quality_record = quality.as_record()
                    if model.ranks() and index is not None:
                        predictions = model.predict([c.genome for c in candidates]).tolist()
                        raw_out = model.predict_outcomes([c.genome for c in candidates])
                        outcome_preds = {
                            "accuracy": raw_out["accuracy"].tolist(),
                            "tokens": raw_out["tokens"].tolist(),
                            "agents": raw_out["agents"].tolist(),
                        }

                chosen_idx = index or 0
                chosen_genome = candidates[chosen_idx].genome
                decision = {
                    "arm": arm,
                    "step": step,
                    "candidates": [c.genome.genome_hash() for c in candidates],
                    "training": [[r.genome.genome_hash(), r.accuracy, r.tokens] for r in history],
                    "fallback": index is None,
                    "gated": list(gated),
                    "digest": chosen_genome.genome_hash(),
                    "predictions": predictions,
                    "index": index,
                }
                decisions.append(decision)
                selected.append(chosen_genome)

                # Post-hoc counterfactual trace on all 12 proposals for audit (never seen)
                pool_genomes = [c.genome for c in candidates]
                cf_search = _evaluate_candidate_set(pool_genomes, SEARCH)
                cf_holdout = _evaluate_candidate_set(pool_genomes, HOLDOUT)
                max_pred = max(predictions) if predictions else None
                tied_top = (
                    sum(1 for p in predictions if p == max_pred) if predictions else len(candidates)
                )
                best_cf_search = max(cf_search.values(), key=lambda r: r.fitness)
                best_cf_holdout = max(cf_holdout.values(), key=lambda r: r.fitness)

                candidate_rows = []
                for idx_c, cand in enumerate(candidates):
                    h = cand.genome.genome_hash()
                    pred_val = predictions[idx_c] if predictions else None
                    is_selected = idx_c == chosen_idx
                    if is_selected:
                        rej_reason = None
                    elif arm == "guided" and index is None:
                        rej_reason = "predictor-fallback"
                    elif arm == "guided" and max_pred is not None and pred_val == max_pred:
                        rej_reason = "tie-breaking-loss"
                    elif arm == "guided":
                        rej_reason = "predictor-rejected"
                    else:
                        rej_reason = "budget-excluded"
                    candidate_rows.append(
                        {
                            "index": idx_c,
                            "genome_hash": h,
                            "agents": len(cand.genome.reachable()),
                            "depth": cand.genome.depth(),
                            "selected": is_selected,
                            "rejection_reason": rej_reason,
                            "predicted_fitness": pred_val,
                            "predicted_accuracy": (
                                outcome_preds["accuracy"][idx_c] if outcome_preds else None
                            ),
                            "predicted_tokens": (
                                outcome_preds["tokens"][idx_c] if outcome_preds else None
                            ),
                            "counterfactual_search_accuracy": cf_search[h].accuracy,
                            "counterfactual_search_fitness": round(cf_search[h].fitness, 6),
                            "counterfactual_holdout_accuracy": cf_holdout[h].accuracy,
                            "counterfactual_holdout_fitness": round(cf_holdout[h].fitness, 6),
                        }
                    )

                traces.append(
                    {
                        "source": "three_way_simulation",
                        "seed": seed,
                        "step": step,
                        "arm": arm,
                        "round_seed": round_seed,
                        "training_size": len(history),
                        "training_best_search_fitness": round(
                            max(r.fitness for r in history), 6
                        ),
                        "selected_hash": chosen_genome.genome_hash(),
                        "selected_index": chosen_idx,
                        "fallback": index is None,
                        "gated_objectives": list(gated),
                        "surrogate_quality": quality_record,
                        "tied_top_count": tied_top,
                        "skipped_counts": {
                            "invalid": sum(1 for s in skipped if s["reason"] == "invalid"),
                            "duplicate": sum(1 for s in skipped if s["reason"] == "duplicate"),
                            "budget_excluded_blind": sum(
                                1 for s in skipped if s["reason"] == "budget-excluded"
                            ),
                        },
                        "best_counterfactual_search_hash": best_cf_search.genome.genome_hash(),
                        "best_counterfactual_search_fitness": round(best_cf_search.fitness, 6),
                        "best_counterfactual_holdout_hash": best_cf_holdout.genome.genome_hash(),
                        "best_counterfactual_holdout_fitness": round(best_cf_holdout.fitness, 6),
                        "missed_better_search": (
                            best_cf_search.fitness > cf_search[chosen_genome.genome_hash()].fitness
                        ),
                        "missed_better_holdout": (
                            best_cf_holdout.fitness
                            > cf_holdout[chosen_genome.genome_hash()].fitness
                        ),
                        "candidates": candidate_rows,
                    }
                )

            for history, record in zip(
                histories.values(), measure(selected, SEARCH, step), strict=True
            ):
                history.append(record)

        winners = {k: max(v, key=lambda r: r.fitness) for k, v in histories.items()}
        finalists = {k: v.genome for k, v in winners.items()} | controls
        arms_out: dict[str, dict] = {}
        search_records: dict[str, dict] = {}

        def _metrics(r: SimpleNamespace) -> dict:
            return {k: v for k, v in vars(r).items() if k != "genome"}

        for name, judged in zip(
            finalists, measure(list(finalists.values()), HOLDOUT, 0), strict=True
        ):
            arm_entry: dict = {"winner": judged.genome.genome_hash(), "judge": _metrics(judged)}
            if name in histories:
                arm_entry.update(
                    search=[r.genome.genome_hash() for r in histories[name]],
                    search_fitness=winners[name].fitness,
                )
                search_records.update(
                    {r.genome.genome_hash(): _metrics(r) for r in histories[name]}
                )
            arms_out[name] = arm_entry

        guided_judge = arms_out["guided"]["judge"]
        report = {
            "seed": seed,
            "simulated": True,
            "totals": totals,
            "failures": {},
            "arms": arms_out,
            "corpus_hash": corpus_hash,
            "grading": BENCHMARK_PROTOCOL,
            "initial": [r.genome.genome_hash() for r in baseline],
            "search_records": search_records,
            "decisions": decisions,
            "fallbacks": sum(d["fallback"] for d in decisions),
            "guided_minus_baseline": {
                arm_name: {
                    metric: guided_judge[metric] - arm_val["judge"][metric]
                    for metric in ("fitness", "accuracy", "tokens", "model_calls")
                }
                for arm_name, arm_val in arms_out.items()
                if arm_name != "guided"
            },
        }
        report["checksum"] = _checksum(report)
        _save_json(seed_dir / "report.json", report)
        reports.append(report)

    guided_decisions = [d for r in reports for d in r["decisions"] if d["arm"] == "guided"]
    mean_holdout = {
        name: {
            metric: round(mean(r["arms"][name]["judge"][metric] for r in reports), 8)
            for metric in ("fitness", "accuracy", "tokens", "model_calls", "agents")
        }
        for name in reports[0]["arms"]
    }
    holdout_correct = {
        name: sum(sum(r["arms"][name]["judge"]["correct"].values()) for r in reports)
        for name in reports[0]["arms"]
    }
    std_holdout_fitness = {
        name: round(stdev(r["arms"][name]["judge"]["fitness"] for r in reports), 8)
        for name in reports[0]["arms"]
    }
    guided_minus_random_sd = round(
        stdev(r["guided_minus_baseline"]["random"]["fitness"] for r in reports), 8
    )

    summary = {
        "simulated": True,
        "grading": BENCHMARK_PROTOCOL,
        "seeds": list(seeds),
        "totals": {k: sum(r["totals"][k] for r in reports) for k in reports[0]["totals"]},
        "mean_holdout": mean_holdout,
        "holdout_correct_over_60": holdout_correct,
        "std_holdout_fitness": std_holdout_fitness,
        "guided_minus_random_fitness_sd": guided_minus_random_sd,
        "same_winner_seeds": {
            name: sum(r["arms"]["guided"]["winner"] == r["arms"][name]["winner"] for r in reports)
            for name in ("random", "evolution", "designer", "solo")
        },
        "fallbacks": sum(r["fallbacks"] for r in reports),
        "guided_rounds": len(guided_decisions),
        "gated_rounds": {
            metric: sum(metric in d["gated"] for d in guided_decisions)
            for metric in ("accuracy", "tokens")
        },
        "guided_tied_top": sum(
            p.count(max(p)) > 1 for d in guided_decisions if (p := d["predictions"])
        ),
        "guided_nonfirst": sum(bool(d["index"]) for d in guided_decisions),
    }
    _save_json(out_dir / "three_way_summary.json", summary)
    return summary, traces


def run_offline_search_repro(
    pool_size: int = 200, seed: int = 20260821
) -> tuple[dict, dict]:
    """Reproduce `scripts/offline_search.py --cache tests/fixtures/cache --pool 200`."""
    found = measurements.load(measurements.FIXTURE_CACHE)
    genomes = [m.genome for m in found]
    outcomes = [Outcome(accuracy=m.accuracy, tokens=m.tokens) for m in found]
    surrogate = OutcomeSurrogate(seed=seed)
    quality = surrogate.report_quality(genomes, outcomes, seed=seed, null_trials=NULL_TRIALS)
    gated = quality.gated_outcomes()
    surrogate.fit(genomes, outcomes, gated=gated)

    rng = random.Random(seed)
    known = {g.genome_hash() for g in genomes}
    seen: set[str] = set()
    candidates: list[tuple[Genome, str]] = []
    rejected = repeats = already = attempts = 0
    while len(candidates) < pool_size and attempts < pool_size * 40:
        attempts += 1
        parent = rng.choice(genomes)
        try:
            child, op = mutate(parent, rng)
        except InvalidMutant:
            rejected += 1
            continue
        digest = child.genome_hash()
        if digest in known:
            already += 1
            continue
        if digest in seen:
            repeats += 1
            continue
        seen.add(digest)
        candidates.append((child, op))

    predictions = surrogate.predict([c for c, _ in candidates])
    ranked = list(zip(candidates, predictions, strict=True))
    if surrogate.ranks():
        ranked.sort(key=lambda p: -p[1])
    top_score = round(float(ranked[0][1]), 4) if ranked else None
    tied_top = (
        sum(1 for _, pred in ranked if round(float(pred), 4) == top_score) if ranked else 0
    )

    summary = {
        "cache": "tests/fixtures/cache",
        "samples": len(found),
        "surrogate_quality": quality.as_record(),
        "gated": gated,
        "pool_requested": pool_size,
        "distinct_viable": len(candidates),
        "rejected_invalid": rejected,
        "duplicates_in_pool": repeats,
        "already_measured": already,
        "ranked": bool(surrogate.ranks()),
        "top_predicted_fitness": top_score,
        "tied_top_count": tied_top,
        "top5": [
            {
                "genome_hash": g.genome_hash(),
                "operator": op,
                "agents": len(g.reachable()),
                "depth": g.depth(),
                "predicted_fitness": round(float(pred), 4),
            }
            for (g, op), pred in ranked[:5]
        ],
    }
    trace = {
        "source": "offline_search_fixture_cache",
        "seed": seed,
        "samples": len(found),
        "gated_objectives": gated,
        "surrogate_quality": quality.as_record(),
        "distinct_viable": len(candidates),
        "rejected_invalid": rejected,
        "duplicates_in_pool": repeats,
        "already_measured": already,
        "top_predicted_fitness": top_score,
        "tied_top_count": tied_top,
        "top_10": [
            {
                "rank": idx,
                "genome_hash": g.genome_hash(),
                "operator": op,
                "agents": len(g.reachable()),
                "depth": g.depth(),
                "predicted_fitness": round(float(pred), 6),
                "rejection_reason": None if idx == 0 else "tie-breaking-loss"
                if round(float(pred), 4) == top_score
                else "predictor-rejected",
            }
            for idx, ((g, op), pred) in enumerate(ranked[:10])
        ],
    }
    _save_json(REPRO_RUNS / "offline_search_summary.json", summary)
    return summary, trace


def audit_grading_and_missingness(
    audit_path: Path = ROOT / "docs" / "answer-audit.json",
    pairs_path: Path = (
        ROOT / "results" / "verification" / "holdout" / "gemini-pairs-2026-12-16.json"
    ),
    out_csv: Path = OUT_ROOT / "grading-audit.csv",
) -> dict:
    """Join `answer-audit.json` (114 rows) and `gemini-pairs-2026-12-16.json` (83 saved)."""
    audit_data = json.loads(audit_path.read_text(encoding="utf-8"))
    pairs_data = json.loads(pairs_path.read_text(encoding="utf-8"))

    by_key: dict[tuple[str, str, str], dict] = {}
    for suite_block in pairs_data["suites"]:
        for row in suite_block["results"]:
            by_key[(row["suite"], row["task_id"], row["network"])] = row

    stops_by_key: dict[tuple[str, str], list[str]] = {}
    for stop_line in pairs_data["stops"]:
        parts = stop_line.split()
        # timestamp task_id network reason
        if len(parts) >= 5:
            stops_by_key.setdefault((parts[2], parts[3]), []).append(parts[4])

    rows_out: list[dict[str, object]] = []
    for entry in audit_data["rows"]:
        key3 = (entry["suite"], entry["task_id"], entry["network"])
        v1 = by_key.get(key3)
        stop_reasons = stops_by_key.get((entry["task_id"], entry["network"]), [])
        rows_out.append(
            {
                "suite": entry["suite"],
                "task_id": entry["task_id"],
                "network": entry["network"],
                "source": entry["source"],
                "legacy": entry["legacy"],
                "first_line": entry["first_line"],
                "reviewed": entry["reviewed"],
                "strict": entry["strict"],
                "verdict": entry["verdict"],
                "reason": entry["reason"],
                "caveat": entry["caveat"] or "",
                "v1_present": v1 is not None,
                "v1_correct": v1["correct"] if v1 is not None else "",
                "v1_tokens": v1["tokens"] if v1 is not None else "",
                "v1_model_calls": v1["model_calls"] if v1 is not None else "",
                "v1_seconds": v1["seconds"] if v1 is not None else "",
                "v1_stop_reasons": ";".join(stop_reasons),
            }
        )

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows_out[0].keys())
    with out_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows_out)

    summary = {
        "audit_rows": len(rows_out),
        "legacy_pass": sum(bool(r["legacy"]) for r in rows_out),
        "first_line_pass": sum(bool(r["first_line"]) for r in rows_out),
        "reviewed_pass": sum(bool(r["reviewed"]) for r in rows_out),
        "strict_pass": sum(bool(r["strict"]) for r in rows_out),
        "ambiguous_count": sum(r["verdict"] == "ambiguous" for r in rows_out),
        "v1_saved_answers": len(by_key),
        "v1_stops_count": len(pairs_data["stops"]),
        "v1_gaps_recovered_in_v2": len(rows_out) - len(by_key),
        "f21_stops": [s for s in pairs_data["stops"] if " F21 " in s],
        "raw_runs_dir_present": (ROOT / "runs").exists(),
    }
    _save_json(REPRO_RUNS / "grading_audit_summary.json", summary)
    return summary


@dataclass(frozen=True)
class ReproResult:
    three_way: dict
    offline_search: dict
    grading_audit: dict


def run_all() -> ReproResult:
    three_way, sim_traces = run_three_way_simulation()
    offline_summary, offline_trace = run_offline_search_repro()
    grading = audit_grading_and_missingness()

    trace_path = OUT_ROOT / "decision-traces.jsonl"
    all_traces = [*sim_traces, offline_trace]
    trace_path.write_text(
        "\n".join(json.dumps(row, allow_nan=False) for row in all_traces) + "\n",
        encoding="utf-8",
    )
    return ReproResult(three_way=three_way, offline_search=offline_summary, grading_audit=grading)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print JSON summary")
    args = parser.parse_args(argv)
    result = run_all()
    if args.json:
        print(json.dumps(asdict(result), indent=2))
    else:
        print("Three-way holdout correct (/60):", result.three_way["holdout_correct_over_60"])
        print("Same winner seeds:", result.three_way["same_winner_seeds"])
        print(
            "Gated rounds:",
            result.three_way["gated_rounds"],
            "Tied top:",
            result.three_way["guided_tied_top"],
        )
        print("Std holdout fitness:", result.three_way["std_holdout_fitness"])
        print("Offline search:", result.offline_search["distinct_viable"], "viable,",
              result.offline_search["tied_top_count"], "tied top at",
              result.offline_search["top_predicted_fitness"])
        print("Grading audit:", result.grading_audit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
