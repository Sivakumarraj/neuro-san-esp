"""Population and budget that survive between wake-ups.

The batch version of this project needed a dozen candidates in one sitting and
died when the provider's daily cap stopped it at three. A service does not have
that problem, because the cap is not an obstacle to a service -- it is its
rhythm. Spend what today allows, write down where you got to, stop, and carry on
tomorrow. A population accumulates over weeks that could never be bought in an
afternoon.

Everything here is therefore built around being interrupted. State is written
after every single evaluation, not at the end of a generation, because the run
is expected to be cut short by an exhausted quota rather than to finish.
"""

from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from esp.service.file_lock import FileLock

logger = logging.getLogger(__name__)

STATE_DIR = Path(os.environ.get("ESP_STATE", "state"))

# How long a model stays retired after it reports its daily budget spent.
#
# An elapsed duration rather than "until tomorrow". Keying the record to the
# UTC calendar day assumes the provider resets on the same boundary, and Google
# resets its free tier at Pacific midnight -- eight hours out. A model can
# therefore answer normally while state still records it exhausted, leaving the
# service idle on budget it has already been given back.
#
# An hour is the right shape of answer because the two mistakes are not
# symmetric. Retrying too early costs one request that returns 429. Retrying too
# late costs every evaluation that could have run in the meantime.
RETRY_EXHAUSTED_AFTER = float(os.environ.get("ESP_RETRY_EXHAUSTED_AFTER", "3600"))


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _today() -> str:
    """A stable bucket for the day's records. UTC, because the service may move
    host and a local-time boundary would double-spend or skip a day when it
    does.

    Note this is a *filing* boundary, not the provider's reset. Nothing may
    assume a model recovers when this rolls over -- see RETRY_EXHAUSTED_AFTER.

    This said UTC and called `date.today()`, which is local. On a host in IST
    -- where this was developed -- the key rolled over five and a half hours
    before the UTC day did, and every exhaustion record filed under the old key
    became unreachable: `is_exhausted` looked up today and found nothing, so the
    service treated spent models as fresh and went back to collecting 429s. Same
    family as the bug that had it idling on budget it already had back, in the
    other direction, and hidden the same way -- by a comment stating the rule
    correctly above code that broke it.
    """
    return _utcnow().date().isoformat()


@dataclass
class Evaluated:
    """One candidate the service has paid to run."""

    genome_hash: str
    origin: str
    fitness: float
    accuracy: float
    tokens: int
    agents: int
    depth: int
    generation: int
    measured_at: str
    model: str
    # The candidate itself, as Genome.canonical().
    #
    # Recording only the hash and the score was a real limitation: an evolved
    # winner could be measured and then never served again, because a hash
    # cannot be turned back into a network. serve_champion could resurrect
    # seeds and nothing else, since seeds are the one thing rebuildable from
    # source. Optional so that state written before this change still loads --
    # those records keep the old behaviour and say so.
    genome: dict | None = None
    # Dollars the measurement cost. Optional for the same reason: state written
    # before it was kept still loads, and selection falls back to tokens.
    cost: float | None = None


def live_input_digest() -> str:
    """Use the evaluator's exact default-suite identity, including grading and corpus."""
    from esp.eval import runner

    return runner._input_digest(runner.TASKS)


@dataclass
class ServiceState:
    """Everything the optimiser needs to pick up where it left off."""

    generation: int = 0
    evaluated: list[Evaluated] = field(default_factory=list)
    # Spend is tracked per day and per model, because that is how the provider
    # meters it. A single global counter would let one exhausted model stall a
    # service that still has budget elsewhere.
    spend: dict[str, dict[str, int]] = field(default_factory=dict)
    # day -> {model: when it reported itself spent}. The timestamp is the point:
    # a bare list could only ever mean "not before tomorrow", and tomorrow is
    # not when the provider's budget returns.
    exhausted: dict[str, dict[str, str]] = field(default_factory=dict)
    last_wake: str = ""
    last_spoke: str = ""
    wakes: int = 0
    input_digest: str | None = field(default_factory=live_input_digest)

    def compatible(self) -> bool:
        return self.input_digest == live_input_digest()

    # ----------------------------------------------------------------- budget

    def spent_today(self, model: str) -> int:
        return self.spend.get(_today(), {}).get(model, 0)

    def record_spend(self, model: str, requests: int) -> None:
        self.spend.setdefault(_today(), {}).setdefault(model, 0)
        self.spend[_today()][model] += requests

    def mark_exhausted(self, model: str) -> None:
        self.exhausted.setdefault(_today(), {})[model] = _utcnow().isoformat()

    def is_exhausted(self, model: str) -> bool:
        """Whether this model is still presumed spent.

        Expires by elapsed time rather than by calendar day. A model retired
        permanently would leave the service dead after its first bad afternoon;
        a model retired until UTC midnight leaves it idle for hours after the
        provider has already reset. Both are the same mistake in different
        sizes -- presuming we know when somebody else's budget comes back.
        """
        for when in self._marks(model):
            try:
                marked = datetime.fromisoformat(when)
            except ValueError:
                continue        # unreadable record is not a reason to stay idle
            if (_utcnow() - marked).total_seconds() < RETRY_EXHAUSTED_AFTER:
                return True
        return False

    def _marks(self, model: str) -> list[str]:
        """When this model was marked spent, today and yesterday.

        Yesterday too, because the expiry is elapsed time and the filing key is
        the calendar day. Read from today alone, a model marked at 23:50 UTC
        was fresh again at 00:10, forty minutes into an hour's retirement.
        """
        yesterday = (_utcnow().date() - timedelta(days=1)).isoformat()
        return [when for day in (_today(), yesterday)
                if (when := self.exhausted.get(day, {}).get(model)) is not None]

    def exhausted_now(self) -> list[str]:
        """The models currently presumed spent, for a wake to report."""
        yesterday = (_utcnow().date() - timedelta(days=1)).isoformat()
        named = {m for day in (_today(), yesterday) for m in self.exhausted.get(day, {})}
        return sorted(m for m in named if self.is_exhausted(m))

    def usable(self, ladder: list[str]) -> list[str]:
        return [model for model in ladder if not self.is_exhausted(model)]

    # ------------------------------------------------------------- population

    def best(self) -> Evaluated | None:
        if not self.compatible():
            return None
        return max(self.evaluated, key=lambda e: e.fitness, default=None)

    def seen(self) -> set[str]:
        if not self.compatible():
            return set()
        return {e.genome_hash for e in self.evaluated}

    def add(self, record: Evaluated) -> bool:
        """Record one measurement. Returns False if it was already held.

        Refusing a duplicate is not tidiness. Every consumer of this list
        treats it as a set of distinct measurements: the Predictor trains on
        it, so a genome present twice has its fitness counted twice and pulls
        the fit toward itself; `best()` and the reports count population size
        from it. One wake did file the same genome twice, two milliseconds
        apart, because the proposal that produced it contained the same mutant
        twice -- fixed there as well, and refused here too, because the cost of
        a silent duplicate is paid by everything downstream rather than by the
        caller that created it.
        """
        if not self.compatible():
            raise ValueError("incompatible population inputs")
        if any(e.genome_hash == record.genome_hash for e in self.evaluated):
            return False
        self.evaluated.append(record)
        return True

    # ------------------------------------------------------------------- I/O

    @classmethod
    def load(cls, directory: Path | None = None, *, repair: bool = True) -> ServiceState:
        """Read the saved state. With repair off an unreadable file raises, so a
        read-only caller such as preflight can report it without moving it."""
        path = (directory or STATE_DIR) / "state.json"
        if not path.exists():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            if not repair:
                raise
            # Re-read under the writer guard before moving a damaged file.
            lease = Lease(directory)
            if not lease.acquire("repair"):
                raise BlockingIOError("optimizer state busy") from exc
            try:
                try:
                    return cls.load(directory, repair=False)
                except (OSError, json.JSONDecodeError):
                    quarantine = path.with_name(f"state.damaged-{int(time.time())}.json")
                    path.replace(quarantine)
                    logger.error("state.json is unreadable (%s); moved to %s", exc, quarantine.name)
                    return cls()
            finally:
                lease.release()
        if not isinstance(raw, dict):
            raise ValueError("state must be a JSON object")
        # Never infer the provenance of labels written before input digests.
        if raw.get("evaluated"):
            raw.setdefault("input_digest", None)
        raw["evaluated"] = [Evaluated(**e) for e in raw.get("evaluated", [])]
        # Older state recorded exhaustion as a bare list of model names, which
        # carried no time and so could only mean "not before tomorrow". Read it
        # as already expired: that makes the service retry once, which is the
        # correct behaviour and costs at most one 429.
        migrated: dict[str, dict[str, str]] = {}
        for day, entry in (raw.get("exhausted") or {}).items():
            if isinstance(entry, list):
                migrated[day] = {model: "1970-01-01T00:00:00+00:00"
                                 for model in entry}
            else:
                migrated[day] = entry
        raw["exhausted"] = migrated
        return cls(**raw)

    def save(self, directory: Path | None = None, *, lease: Lease | None = None) -> Path:
        directory = directory or STATE_DIR
        if lease is None:
            writer = Lease(directory)
            if not writer.acquire("save"):
                raise BlockingIOError("optimizer state busy")
            try:
                return self.save(directory, lease=writer)
            finally:
                writer.release()
        if not lease.owns(directory):
            raise RuntimeError("state write requires the active lease for this directory")
        path = directory / "state.json"
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        temporary.replace(path)
        return path


class Lease:
    """A single-host writer lock. Only the OS guard establishes ownership.

    The metadata is diagnostic and may survive process death. Accept the old
    seconds argument for callers upgrading from time-based leases.
    """

    def __init__(self, directory: Path | None = None, seconds: float | None = None) -> None:
        self.path = (directory or STATE_DIR) / "lease.json"
        self._guard = FileLock(self.path.with_name("lease.json.guard"))
        self._pid: int | None = None

    def owns(self, directory: Path) -> bool:
        return self._pid == os.getpid() and self.path.parent.resolve() == directory.resolve()

    def acquire(self, owner: str) -> bool:
        if self._pid is not None or not self._guard.acquire(blocking=False):
            return False
        try:
            self.path.write_text(
                json.dumps({"owner": owner, "pid": os.getpid(), "taken_at": time.time(),
                            "taken_at_iso": _utcnow().isoformat()}),
                encoding="utf-8")
            self._pid = os.getpid()
            return True
        except BaseException:
            self._guard.release()
            raise

    def release(self) -> None:
        if self._pid != os.getpid():
            return
        self._pid = None
        try:
            self.path.unlink(missing_ok=True)
        finally:
            self._guard.release()

    def holder(self) -> dict[str, Any] | None:
        try:
            held = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return held if isinstance(held, dict) else None
