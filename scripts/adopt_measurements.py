"""Import a compatible live evaluation cache into the optimizer.

Historical measurements without an input digest remain available to offline
search. They cannot establish the inputs of a live deployment.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from esp.config import provider_for
from esp.eval import measurements, runner
from esp.eval.runner import CACHE_DIR
from esp.genome.definition import DEFAULT_MODEL
from esp.service.state import STATE_DIR, Evaluated, Lease, ServiceState, live_input_digest

ROOT = Path(__file__).resolve().parent.parent


def adopt(state_dir: Path, cache_dir: Path, source: Path | None = None,
          force: bool = False) -> tuple[int, int]:
    """Returns (records adopted, cache files primed)."""
    try:
        found = measurements.load(source)
    except ValueError as exc:
        raise SystemExit(f"cannot adopt mixed or conflicting measurements: {exc}") from exc
    if not found:
        raise SystemExit(
            f"no usable measurements in {source or measurements.FIXTURE_CACHE}")

    # Children inherit the parent model. Check the deployment before importing.
    configured = provider_for(DEFAULT_MODEL)
    measured_on = {provider_for(record.genome.default_model) for record in found}
    if measured_on != {configured}:
        raise SystemExit(
            f"these measurements were taken on {', '.join(sorted(map(str, measured_on)))} "
            f"and this deployment is configured for {configured} ({DEFAULT_MODEL}). "
            "Measurements do not cross providers -- a fitness measured on one model "
            "does not describe the same network on another. Measure the seeds on "
            "your own provider instead: make baseline")

    # Validate the entire import before touching state or the destination cache.
    # Keep the validated bytes so a concurrent source replacement cannot cause
    # a different entry to be copied under the verified score.
    directory = source or measurements.FIXTURE_CACHE
    digest = live_input_digest()
    entries = []
    for record in found:
        origin = directory / f"{record.genome_hash}.json"
        try:
            text = origin.read_text(encoding="utf-8")
            raw = json.loads(text)
            if (raw.get("input_digest") != digest or raw.get("settings") != runner.run_settings()
                    or raw.get("genome_hash") != record.genome_hash
                    or [r["task_id"] for r in raw["results"]] != [t.task_id for t in runner.TASKS]):
                raise ValueError("missing or incompatible input digest, settings or tasks")
            evaluation = runner.evaluation_from_cache(raw)
            runner.refuse_unmeasured(evaluation.results, evaluation.tokens)
            if (evaluation.accuracy, evaluation.tokens, evaluation.agents, evaluation.depth) != (
                    record.accuracy, record.tokens, record.agents, record.depth):
                raise ValueError("measurement changed while reading")
        except (AttributeError, KeyError, OSError, TypeError, ValueError) as exc:
            raise SystemExit(f"{origin} is replay-only: {exc}") from exc
        target = cache_dir / runner.cache_path_for(record.genome).relative_to(runner.CACHE_DIR)
        entries.append((record, evaluation.cost, target, text))

    lease = Lease(state_dir)
    if not lease.acquire("adoption"):
        raise SystemExit(f"optimizer state busy: {state_dir}")
    try:
        state = ServiceState.load(state_dir, repair=False)
        if not state.compatible() or any(
                provider_for(r.model) != configured for r in state.evaluated):
            raise SystemExit("incompatible population inputs or provider; use a fresh ESP_STATE")
        if state.evaluated and not force:
            raise SystemExit(
                f"{state_dir}/state.json already holds {len(state.evaluated)} "
                "measurements -- pass --force to add these to it anyway")

        adopted = 0
        pending = []
        for record, cost, target, text in entries:
            if target.exists():
                if json.loads(target.read_text(encoding="utf-8")) != json.loads(text):
                    raise SystemExit(f"conflicting cache entry: {target}")
            else:
                pending.append((target, text))
            adopted += state.add(Evaluated(
                genome_hash=record.genome_hash, origin=record.origin,
                fitness=record.fitness, accuracy=record.accuracy, cost=cost,
                tokens=record.tokens, agents=record.agents, depth=record.depth,
                generation=0, measured_at="", model=record.genome.default_model,
                genome=record.genome.canonical()))

        for target, text in pending:
            target.parent.mkdir(parents=True, exist_ok=True)
            runner._write_atomically(target, text)
        state.generation = max(state.generation, 1)
        state.save(state_dir, lease=lease)
        return adopted, len(pending)
    finally:
        lease.release()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", default=str(STATE_DIR))
    parser.add_argument("--cache", default=None,
                        help=f"evaluation cache to prime (default {CACHE_DIR})")
    parser.add_argument("--source", default=None,
                        help="live cache directory (committed measurements are replay-only)")
    parser.add_argument("--force", action="store_true",
                        help="add to a state that already holds measurements")
    args = parser.parse_args()

    adopted, primed = adopt(
        Path(args.state), Path(args.cache) if args.cache else CACHE_DIR,
        Path(args.source) if args.source else None, args.force)

    state = ServiceState.load(Path(args.state), repair=False)
    best = state.best()
    print(f"adopted {adopted} measurement(s) into {args.state}/state.json "
          f"({len(state.evaluated)} in the population), primed {primed} "
          f"cache entr{'y' if primed == 1 else 'ies'}")
    if best:
        print(f"best: {best.origin} ({best.genome_hash}) "
              f"acc={best.accuracy:.4f} tokens={best.tokens:,} "
              f"agents={best.agents} fitness={best.fitness:+.4f}")
    print(f"\nThe next wake will reuse "
          f"{len(state.evaluated)} real samples.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
