"""The head-to-head: the designer's network against the search's champion, on
questions neither was chosen on, repeated, under an estimated spending threshold.

Why this exists. The committed result -- an evolved network ahead of the
designer on the seventeen built-in questions -- was selected and scored on the
same seventeen, each network measured once. Three things in that data say a
one-question lead there is not evidence:

* Two of the twelve measured networks are the designer's own network plus an
  exact copy of one specialist (esp/genome/prune.py). Removing the copy gives
  back the designer's genome, yet both scored 15/17 to its 14/17.
  Identical capability, one question apart: that is the noise floor.
* The one change the search made that a copy does not explain is the router's
  model: the two leading networks promoted the Coordinator and left every
  worker on the cheap model.
* A live rerun on twenty fresh questions tied on accuracy, and a second one was
  not a comparison at all: the free tier ran out mid-run and failover moved
  every agent of both networks onto one model.

So the contenders are the designer and the champion with its copy removed --
the designer plus a stronger router, the one decision left standing -- each
moved onto the configured provider rung for rung (esp/serving.py). They are
asked the same judge questions, interleaved chunk by chunk so neither gets the
provider on a better hour, with models pinned (ESP_PIN_MODELS) so nothing is
substituted mid-run, and every repeat is kept, because one run of a network is
one draw.

Completed batches and daily quota interruptions are journalled. Spending is
estimated before dispatch. Use provider limits for a binding ceiling.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from esp.eval import accounting as usage
from esp.eval.tasks import Task
from esp.genome.definition import Genome

CHUNK = 4
# What one question costs a network in tokens, measured: 3.5k to 11.5k on the
# committed and live Gemini runs, counted once (esp/eval/accounting.py). The
# estimate is near the top of that range, but is not an upper bound.
TOKENS_PER_QUESTION = 10_000
# Share of a network's tokens its router spends. The Coordinator reads every
# specialist's report, so it carries more than an equal share.
ROUTER_SHARE = 0.4


@dataclass(frozen=True)
class Contender:
    label: str
    genome: Genome
    origin: str               # which committed measurement it came from, and how

    @property
    def genome_hash(self) -> str:
        return self.genome.genome_hash()

    def models(self) -> dict[str, str]:
        return {name: agent.model or self.genome.default_model
                for name, agent in sorted(self.genome.agents.items())}


def contenders() -> list[Contender]:
    """The designer's network, and the committed champion with its copies
    removed, both on the configured provider."""
    from esp.eval import measurements
    from esp.genome.prune import copies, without_copies
    from esp.genome.seeds import designer_shaped
    from esp.serving import measurable

    designer = designer_shaped()
    best = measurements.best()
    if best is None:
        raise RuntimeError("no committed measurements to take a champion from")
    removed = copies(best.genome)
    champion = without_copies(best.genome)
    return [
        Contender("designer", measurable(designer).genome,
                  "seed:designer_shaped, the network the designer produces"),
        Contender("champion", measurable(champion).genome,
                  f"{best.genome_hash} (committed best), with "
                  f"{', '.join(removed) or 'nothing'} removed"),
    ]


def review_pair() -> list[Contender]:
    """Designer and the earlier 2cc4 topology on one configured model."""
    from esp.evolve import paid
    from esp.genome.definition import DEFAULT_MODEL
    from esp.serving import retarget

    return [
        Contender("designer", retarget(paid.judged_designer(), DEFAULT_MODEL, DEFAULT_MODEL),
                  f"historical Designer {paid.DESIGNER_HASH}, model matched"),
        Contender("2cc4", retarget(paid.winner(), DEFAULT_MODEL, DEFAULT_MODEL),
                  f"historical 2cc4 {paid.WINNER_HASH}, model matched"),
    ]


def estimate_cost(contender: Contender, questions: int,
                  tokens_per_question: int = TOKENS_PER_QUESTION) -> float:
    """Dollars for `questions` question-runs, from list prices."""
    from esp.eval.pricing import blended

    router = contender.genome.top
    models = contender.models()
    workers = [m for name, m in models.items() if name != router]
    worker_price = (sum(blended(m) for m in workers) / len(workers)
                    if workers else blended(models[router]))
    price = ROUTER_SHARE * blended(models[router]) + (1 - ROUTER_SHARE) * worker_price
    return questions * tokens_per_question / 1e6 * price


@dataclass
class Plan:
    tasks: list[Task]
    repeats: int
    budget: float
    field_: list[Contender] = field(default_factory=list)
    chunk_size: int = CHUNK

    def chunks(self) -> list[list[Task]]:
        return [self.tasks[i:i + self.chunk_size]
                for i in range(0, len(self.tasks), self.chunk_size)]

    def order(self) -> list[tuple[int, int, Contender]]:
        """(repeat, chunk index, contender), interleaved, alternating which
        network goes first so neither always meets the provider second."""
        steps = []
        for repeat in range(self.repeats):
            for index in range(len(self.chunks())):
                pair = list(self.field_)
                if (repeat + index) % 2:
                    pair.reverse()
                steps.extend((repeat, index, c) for c in pair)
        return steps

    def estimate(self) -> float:
        runs = len(self.tasks) * self.repeats
        return sum(estimate_cost(c, runs) for c in self.field_)

    def describe(self) -> str:
        lines = [f"{len(self.tasks)} questions x {len(self.field_)} networks x "
                 f"{self.repeats} repeats = {len(self.tasks) * len(self.field_) * self.repeats}"
                 " question-runs",
                 f"estimated ${self.estimate():.2f} at {TOKENS_PER_QUESTION:,} tokens a "
                 f"question; estimated stopping threshold ${self.budget:.2f}",
                 "A batch can exceed the threshold. Use provider limits for a hard ceiling."]
        for c in self.field_:
            lines.append(f"  {c.label:9} {c.genome_hash}  {c.origin}")
            for agent, model in c.models().items():
                lines.append(f"      {agent:20} {model}")
        return "\n".join(lines)


Measure = Callable[[Contender, list[Task]], dict]


def read_rows(path: Path, repair: bool = False) -> list[dict]:
    """Every complete row of a log.

    A run killed while writing a row left half a line, and both resume and the
    summary crashed on it. A half row at the end is dropped, and with `repair`
    cut off the file too so its chunk is measured again; a broken row anywhere
    else is corruption, and still raises.
    """
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    rows = []
    for number, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            if number != len(lines) - 1:
                raise
            print(f"{path}: dropped a row cut off mid-write ({len(line)} characters)",
                  file=sys.stderr)
            if repair:
                path.write_text(text[:text.rfind(line)], encoding="utf-8")
    return rows


def check_manifest_rows(identity: dict, rows: list[dict]) -> str:
    """Verify that each row belongs to the declared run and return its ID."""
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    for r in rows:
        if (r.get("manifest_id") != digest
                or identity["networks"].get(r["label"]) != r["genome_hash"]
                or not 0 <= r["repeat"] < identity["repeats"]
                or bool(r.get("rehearsal")) != identity["rehearsal"]
                or r.get("settings", identity["settings"]) != identity["settings"]):
            raise ValueError("log contains rows from another run; use a new --out directory")
    return digest


def scorable_rows(rows: list[dict]) -> list[dict]:
    """Keep all charges, but withhold answers until the whole batch is saved."""
    def key(row):
        return (row.get("run"), row["label"], row["genome_hash"],
                row.get("repeat"), row.get("chunk"))

    complete = {key(r) for r in rows if not r.get("partial")}
    return [r if key(r) in complete else {**r, "results": []} for r in rows]


class Log:
    """Append-only record of every chunk measured."""

    def __init__(self, path: Path):
        self.path = path
        self.rows: list[dict] = []
        self.manifest_id: str | None = None
        if path.exists():
            # Rows written before the accounting fix carry doubled usage; read
            # every row in one set of units (esp/eval/accounting.py).
            self.rows = [usage.normalised(row) for row in read_rows(path, repair=True)]

    def bind(self, plan: Plan, manifest: Path, suite: str, provider: str,
             rehearsal: bool = False) -> None:
        """Check the run identity before either dispatch or reporting."""
        from esp.eval.runner import run_settings

        identity = {
            "schema": 2, "suite": suite, "task_count": len(plan.tasks),
            "tasks_sha256": hashlib.sha256(
                json.dumps([asdict(t) for t in plan.tasks], sort_keys=True).encode()
            ).hexdigest(),
            "repeats": plan.repeats, "chunk_size": plan.chunk_size,
            "provider": provider, "rehearsal": rehearsal,
            "networks": {c.label: c.genome_hash for c in plan.field_},
            "settings": run_settings(),
        }
        if any(bool(r.get("rehearsal")) != rehearsal for r in self.rows):
            raise ValueError("live and rehearsal results need separate --out directories")
        if clash := self.clash(plan):
            raise ValueError(clash)
        if manifest.exists():
            saved = json.loads(manifest.read_text(encoding="utf-8"))
            if saved == {**identity, "schema": 1}:
                return  # Previous head-to-head manifests predate per-row IDs.
            if saved != identity:
                raise ValueError("the run manifest differs; use a new --out directory")
        elif self.rows:
            raise ValueError("existing log has no manifest; use a new --out directory")
        else:
            manifest.parent.mkdir(parents=True, exist_ok=True)
            with manifest.open("x", encoding="utf-8") as out:
                json.dump(identity, out, indent=2)
                out.write("\n")
        self.manifest_id = check_manifest_rows(identity, self.rows)

    def batch(self, repeat: int, index: int, contender: Contender) -> list[dict]:
        return [r for r in self.rows if r["repeat"] == repeat and r["chunk"] == index
                and r["label"] == contender.label and r["genome_hash"] == contender.genome_hash]

    def done(self, repeat: int, index: int, contender: Contender) -> bool:
        return any(not r.get("partial") for r in self.batch(repeat, index, contender))

    def clash(self, plan: Plan) -> str | None:
        """Why this plan cannot resume this log, or None if it can.

        Resume matched a chunk on (repeat, index, network) alone, so a log
        measured on one question set was resumed on another and reported
        complete, and a run at one search width resumed one made at another.
        Rows written before the settings were recorded carry none and are taken
        on their questions alone.
        """
        from esp.eval.runner import run_settings

        chunks, settings = plan.chunks(), run_settings()
        networks = {c.label: c.genome_hash for c in plan.field_}
        remaining = {}
        for r in self.rows:
            index, repeat = r.get("chunk"), r.get("repeat")
            if (type(index) is not int or not 0 <= index < len(chunks)
                    or type(repeat) is not int or not 0 <= repeat < plan.repeats
                    or networks.get(r.get("label")) != r["genome_hash"]):
                return f"{self.path} contains an unrelated batch; use a new --out"
            asked = [x["task_id"] for x in r["results"]]
            key = (r["label"], repeat, index)
            pending = remaining.get(key, [t.task_id for t in chunks[index]])
            if (not pending or r.get("dispatched", asked) != pending
                    or asked != [t for t in pending if t in asked]
                    or (not r.get("partial") and asked != pending)):
                return (f"{self.path} holds chunk {index} with questions "
                        f"{', '.join(asked[:2])}..., not this plan's: measure into a new --out")
            remaining[key] = [t for t in pending if t not in asked]
            if r.get("settings") not in (None, settings):
                return (f"{self.path} was measured with {r['settings']}, this run uses "
                        f"{settings}: measure into a new --out")
        return None

    def spent(self) -> float:
        return math.fsum(r["cost"] for r in self.rows)

    def add(self, row: dict) -> None:
        if self.manifest_id:
            row = {**row, "manifest_id": self.manifest_id}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as out:
            out.write(json.dumps({**row, "accounting": usage.ACCOUNTING}) + "\n")
        self.rows.append(row)


def run(plan: Plan, measure: Measure, log: Log, say=print, *,
        max_batches: int | None = None) -> str:
    """Forecast before dispatch and report any actual overrun, even on the final batch."""
    from esp.eval.runner import DailyQuotaExhausted

    clash = log.clash(plan)
    if clash:
        say(f"stopping: {clash}")
        return f"ValueError: {clash}"
    chunks = plan.chunks()
    batches = 0
    if log.spent() > plan.budget:
        say("stopping: recorded charges already exceed the estimated threshold")
        return "budget_overrun"
    for repeat, index, contender in plan.order():
        if log.done(repeat, index, contender):
            continue
        if max_batches is not None and batches >= max_batches:
            say("paused at the invocation batch limit")
            return "batch_limit"
        completed = {x["task_id"] for r in log.batch(repeat, index, contender)
                     for x in r["results"]}
        chunk = [t for t in chunks[index] if t.task_id not in completed]
        mine = [r for r in log.rows if r["genome_hash"] == contender.genome_hash
                and r["results"]]
        # Forecast from the dearest observed cost per question.
        per_question = (max(r["cost"] / len(r["results"]) for r in mine)
                        if mine else estimate_cost(contender, 1))
        if log.spent() + per_question * len(chunk) > plan.budget:
            say(f"stopping: next batch projected above the ${plan.budget:.2f} threshold "
                f"(spent ${log.spent():.4f})")
            return "budget"
        batch = {"label": contender.label, "genome_hash": contender.genome_hash,
                 "repeat": repeat, "chunk": index}
        try:
            outcome = measure(contender, chunk)
        except DailyQuotaExhausted as exc:
            # Failed requests may have consumed more than the reported totals.
            partial = (_usage_row(contender, exc.run) if exc.run is not None else
                       {"results": [], "cost": 0.0, "tokens": 0})
            finished, interrupted = [], []
            for result in partial["results"]:
                if result["infrastructure"] or result["status"] != "attempted" or result["error"]:
                    interrupted.append(result)
                else:
                    finished.append(result)
            log.add({**batch, **partial, "partial": True, "needs_reconciliation": True,
                     "dispatched": [t.task_id for t in chunk], "results": finished,
                     "interrupted": interrupted})
            say(f"stopping: {exc}; saved {len(finished)} answers, "
                f"${log.spent():.4f} known spend. Reconcile usage with the provider.")
            return f"{type(exc).__name__}: {exc}"
        except OSError as exc:
            say(f"stopping: {contender.label} chunk {index} repeat {repeat}: {exc}")
            return f"{type(exc).__name__}: {exc}"
        log.add({**batch, **outcome})
        batches += 1
        right = sum(r["correct"] for r in outcome["results"])
        say(f"{contender.label:9} repeat {repeat} chunk {index:2}: {right}/{len(chunk)}  "
            f"{outcome['tokens']:,} tokens  ${outcome['cost']:.4f}  "
            f"(spent ${log.spent():.4f})")
        if log.spent() > plan.budget:
            say(f"stopping: estimated threshold exceeded by ${log.spent() - plan.budget:.4f}")
            return "budget_overrun"
    return "done"


def summarise(log: Log, plan: Plan) -> dict:
    """Per network: accuracy over every question-run it finished, tokens and
    dollars per question; and the questions the two answered differently."""
    if clash := log.clash(plan):
        raise ValueError(clash)
    scored = scorable_rows(log.rows)
    networks = {}
    for c in plan.field_:
        rows = [r for r in scored if r["label"] == c.label]
        results = [x for r in rows for x in r["results"]]
        asked = len(results)
        unfinished = sum(x["infrastructure"] for x in results)
        right = sum(x["correct"] for x in results)
        tokens = sum(r["tokens"] for r in rows)
        cost = sum(r["cost"] for r in rows)
        networks[c.label] = {
            "genome_hash": c.genome_hash, "origin": c.origin, "models": c.models(),
            "question_runs": asked, "correct": right, "unfinished": unfinished,
            "accuracy": round(right / asked, 4) if asked else None,
            "answered_accuracy": (round(right / (asked - unfinished), 4)
                                  if asked > unfinished else None),
            "tokens": tokens, "cost": round(cost, 6),
            "tokens_per_question": round(tokens / asked) if asked else None,
            "cost_per_question": round(cost / asked, 6) if asked else None,
        }

    # Paired by question: how often each network was right on it, over repeats.
    rate: dict[str, dict[str, list[bool]]] = {}
    for r in scored:
        for x in r["results"]:
            if not x["infrastructure"]:
                rate.setdefault(x["task_id"], {}).setdefault(r["label"], []).append(
                    x["correct"])
    labels = [c.label for c in plan.field_]
    better = {label: [] for label in labels}
    if len(labels) == 2:
        a, b = labels
        for task_id, seen in sorted(rate.items()):
            if a in seen and b in seen:
                ra, rb = sum(seen[a]) / len(seen[a]), sum(seen[b]) / len(seen[b])
                if ra > rb:
                    better[a].append(task_id)
                elif rb > ra:
                    better[b].append(task_id)
    return {"networks": networks, "better_on": better,
            "needs_reconciliation": any(r.get("needs_reconciliation") for r in log.rows),
            "budget_overrun": round(max(0.0, log.spent() - plan.budget), 6),
            "spent": round(log.spent(), 6), "questions": len(plan.tasks),
            "repeats": plan.repeats}


def render(summary: dict) -> str:
    lines = [f"spent ${summary['spent']:.4f} on {summary['questions']} questions "
             f"x {summary['repeats']} repeats"]
    if summary.get("needs_reconciliation"):
        lines.append("Usage may be incomplete. Reconcile charges with the provider.")
    if summary.get("budget_overrun"):
        lines.append(f"Estimated threshold exceeded by ${summary['budget_overrun']:.4f}")
    for label, n in summary["networks"].items():
        if not n["question_runs"]:
            lines.append(f"  {label:9} no complete batches")
            continue
        lines.append(
            f"  {label:9} {n['correct']}/{n['question_runs']} = {n['accuracy']:.1%}"
            f"  (unfinished {n['unfinished']})  {n['tokens_per_question']:,} tokens/q"
            f"  ${n['cost_per_question']:.5f}/q  total ${n['cost']:.4f}")
    for label, ids in summary["better_on"].items():
        lines.append(f"  {label} more often right on {len(ids)}: {' '.join(ids) or '-'}")
    return "\n".join(lines)


def rehearsal_measure(contender: Contender, chunk: list[Task]) -> dict:
    """A stand-in provider: deterministic answers and plausible spend, $0.

    Exercises everything a paid run does except the calls. Nothing it
    produces is a measurement.
    """
    results, tokens = [], 0
    for task in chunk:
        rng = random.Random(f"{contender.genome_hash}:{task.task_id}")
        correct = rng.random() < 0.85
        results.append({"task_id": task.task_id, "hops": task.hops, "correct": correct,
                        "seconds": 1.0, "answer": task.answer if correct else "?",
                        "error": "", "infrastructure": False})
        tokens += rng.randrange(3_000, 10_000)
    return {"results": results, "tokens": tokens,
            "cost": estimate_cost(contender, len(chunk), tokens // len(chunk)),
            "seconds": 1.0, "rehearsal": True}


def live_measure(contender: Contender, chunk: list[Task]) -> dict:
    """Ask the real provider."""
    from esp.eval.runner import write_network
    from esp.measure import measure

    path = write_network(contender.genome)
    report = measure(str(path), chunk, suite="meridian-judge-200", workers=CHUNK)
    return _usage_row(contender, report)


def _usage_row(contender: Contender, report) -> dict:
    """Price both complete and interrupted attempts from their full token totals."""
    from esp.eval.runner import run_settings

    listed = estimate_cost(contender, 1, report.tokens)
    return {"results": [asdict(r) for r in report.results], "tokens": report.tokens,
            "cost": max(report.cost, listed), "reported_cost": report.cost,
            "listed_cost": round(listed, 6), "seconds": report.seconds,
            "requests": report.requests,
            "models": contender.models(), "settings": getattr(report, "settings", run_settings())}
