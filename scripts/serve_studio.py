"""Serve every measured network at once, in neuro-san's own studio UI.

`serve_champion.py` writes one network and answers the question "can I talk to
the winner". This answers a better one: **why** is it the winner. It renders
every measured topology as its own servable agent, so the accelerator UI lists
them side by side and the same question can be put to each -- the shape the
designer produces, the hand-written alternatives, and the evolved network that
beat them. The difference between a demo and an instrument is whether the
comparison is visible, and the comparison is the entire result of this project.

Nothing here is a mock-up. Each agent is the genome that earned its score,
rendered to the HOCON neuro-san serves, and the scores quoted in each agent's
description are the measured ones. Two things differ from the measured form, and
both are stated in the description the UI shows (`esp/serving.py`): the front
man explains its answer instead of returning the bare value the scorer needs,
and on a deployment configured for another provider the models move rung for
rung. Each network also carries the four showcase questions, which the UI
offers as one-click prompts.

    python scripts/serve_studio.py          # write the registries
    make studio                             # write them, then launch the UI

The evaluator is included and public, so a measurement can be asked for from
the same chat panel ("measure the designer's shape against the best evolved
network"). The CLI omits the optimizer unless --enable-optimizer is requested. It is private in the
deployed manifest: it spends the day's whole evaluation budget when poked.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from esp.config import bootstrap, configured_provider, default_model_for, llm_config, provider_for
from esp.eval import measurements
from esp.eval.tasks import TASKS
from esp.evolve import paid
from esp.serving import SHOWCASE, display_question, presentable

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "registries"

# Generated files, one per measured network plus the manifest that lists them.
# The manifest is prefixed; each network file leads with its fitness rank, so
# .gitignore can name them as a set and a hand-edited copy cannot be mistaken
# for something maintained. The rank leads because the file name is the agent
# name in the UI, and nsflow's sidebar truncates it: under a shared "studio_"
# prefix all twelve networks read "studio..." and none could be told apart.
PREFIX = "studio_"
RANKED = re.compile(r"^r\d\d_")
SEARCH_CLASS = '"class": "esp.eval.corpus_tool.CorpusSearch",'
JUDGED_SEARCH_CLASS = '"class": "esp.eval.corpus_tool.JudgedWidthSearch",'


def file_stem(name: str, rank: int) -> str:
    return f"r{rank:02d}_{name}"


def served_name(path: Path) -> str:
    """The network name a generated file was written for, rank removed."""
    return RANKED.sub("", path.stem)


def _base_name(record) -> str:
    """A name a person can pick out of a list in the UI.

    The genome hash identifies a network and is not what anybody wants to
    read. `mut:reassign_model` becomes `evolved_reassign_model`, and the hash
    goes in the description where it can still be matched back to
    results/history.json.
    """
    origin = record.origin or record.genome_hash
    if origin.startswith("seed:"):
        return f"seed_{origin.removeprefix('seed:')}"
    stem = re.sub(r"[^a-z0-9_]+", "_", origin.removeprefix("mut:").lower())
    return f"evolved_{stem}" if stem else f"evolved_{record.genome_hash[:8]}"


def agent_names(records) -> list[str]:
    """One distinct filename per network, readable where it can be.

    An operator can win twice. `split_agent` produced two of the eleven
    measured networks, and naming both after the operator alone had the second
    overwrite the first on disk while the manifest listed the same file twice
    -- so eleven measured networks became nine served ones, silently, and the
    two that vanished were ranked second and third. Only the colliding names
    carry a hash, so the common case stays legible.
    """
    bases = [_base_name(record) for record in records]
    repeated = {name for name in bases if bases.count(name) > 1}
    return [f"{name}_{record.genome_hash[:8]}" if name in repeated else name
            for name, record in zip(bases, records, strict=True)]


def describe(record, rank: int, total: int) -> str:
    """What this network is, in the one line the UI shows next to its name."""
    kind = ("the shape neuro-san's agent_network_designer produces"
            if record.origin == "seed:designer_shaped" else
            "a hand-written starting topology" if not record.evolved else
            f"evolved by the {record.origin.removeprefix('mut:')} operator")
    return (f"Rank {rank} of {total} by measured fitness ({record.fitness:+.4f}): "
            f"{kind}. Scored {record.accuracy:.2%} on {len(TASKS)} multi-hop "
            f"questions using {record.tokens:,} tokens across {record.agents} "
            f"agent(s), measured on {record.genome.default_model}. "
            f"Genome {record.genome_hash}. Chosen by measurement, not guessing.")


def render(genome, description: str) -> str:
    """A measured genome as the HOCON the UI serves, its description beside it."""
    served = presentable(genome)
    metadata = {
        "description": description + " " + served.note(genome.default_model),
        # What nsflow offers as one-click prompts. Without it the UI shows
        # only its own generic "What all can you help us with?", which this
        # network -- built to answer questions about one invented company
        # -- cannot usefully answer.
        "sample_queries": [display_question(task) for task in SHOWCASE],
    }
    return served.genome.to_hocon().replace(
        '"metadata": {"description": "ESP candidate network."},',
        '"metadata": ' + json.dumps(metadata) + ",")


def heldout_pair() -> list[tuple[str, str]]:
    """The held-out head-to-head as it was judged: (file stem, HOCON).

    The studio listed only the twelve networks ranked on the seventeen built-in
    questions, so the network the README leads with, and the designer's shape
    it beat, could not be opened in neuro-san's own UI at all. Both were judged
    at 10 documents a search, which the search class carries (JudgedWidthSearch).
    Empty when this checkout has no results/headtohead/: the descriptions quote
    figures read from there.
    """
    try:
        judged = paid.judged()
    except FileNotFoundError:
        return []
    cheap, strong = paid.MEASURED_LADDER
    width = (f" Every search returns {paid.WINNER_SEARCH_RESULTS} documents, as when "
             "both were judged.")
    winner = (f"The network that won on questions it was never chosen on: "
              f"{judged.accuracy:.1%} correct against {judged.designer_accuracy:.1%} for "
              f"the designer's shape, over {judged.question_runs} question-runs each (sign "
              f"test p = {judged.sign_test_p}), with {-judged.token_change:.0%} fewer tokens "
              f"and {judged.cost_change:.0%} more dollars a question. Its Researcher runs "
              f"{strong}, its Coordinator {cheap}. Genome {paid.WINNER_HASH}." + width)
    designer = (f"The shape neuro-san's agent_network_designer produces, every agent on "
                f"{cheap}, as it was judged against {paid.WINNER_NAME}: "
                f"{judged.designer_accuracy:.1%} over {judged.question_runs} question-runs. "
                f"Genome {paid.DESIGNER_HASH}." + width)
    # The stems lead with an h, so the pair sorts above the ranked twelve: it is
    # the README's headline, and the ranks are fitness on the seventeen built-in
    # questions, where the winner was never measured.
    pair = []
    for stem, genome, description in (
            (f"h1_heldout_{paid.WINNER_NAME}", paid.winner(), winner),
            ("h2_heldout_designer", paid.judged_designer(), designer)):
        body = render(genome, description)
        if SEARCH_CLASS not in body:
            raise SystemExit(f"{stem} has no search tool to serve at its judged width")
        pair.append((stem, body.replace(SEARCH_CLASS, JUDGED_SEARCH_CLASS)))
    return pair


def write(records, include_optimizer: bool = True,
          heldout: bool = False) -> tuple[list[Path], Path]:
    """Write one file per measured network, and the manifest that serves them.

    `heldout` also writes the held-out pair (`heldout_pair`) and lists it first.
    Only the measured networks' files are returned, in the order of `records`.
    """
    REGISTRY.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    entries: list[str] = []

    # Last run's files first: ranks move when the population changes, and a
    # stale file under an old rank would be a network nobody measured as that.
    for stale in [*REGISTRY.glob("r[0-9][0-9]_*.hocon"), *REGISTRY.glob("h[0-9]_*.hocon"),
                  *REGISTRY.glob(f"{PREFIX}*.hocon")]:
        stale.unlink()

    if heldout:
        for stem, body in heldout_pair():
            path = REGISTRY / f"{stem}.hocon"
            path.write_text(body, encoding="utf-8")
            entries.append(f'    "{path.name}": {{"serve": true, "public": true}},')

    names = agent_names(records)
    for rank, (record, name) in enumerate(zip(records, names, strict=True),
                                         start=1):
        path = REGISTRY / f"{file_stem(name, rank)}.hocon"
        path.write_text(render(record.genome, describe(record, rank, len(records))),
                        encoding="utf-8")
        written.append(path)
        entries.append(f'    "{path.name}": {{"serve": true, "public": true}},')

    evaluator_name = "evaluator.hocon"
    model = (os.environ.get("ESP_DEFAULT_MODEL", "").strip()
             or default_model_for(configured_provider()))
    if provider_for(model) == "openrouter":
        # Keep the tracked evaluator's tools and prompts, but ensure the Studio
        # front agent uses the same provider as the networks it measures.
        template = (ROOT / "registries" / evaluator_name).read_text(encoding="utf-8")
        config = json.dumps(llm_config(model))
        body, replaced = re.subn(r'^    "llm_config": \{\n.*?^    \},',
                                 lambda _: f'    "llm_config": {config},', template,
                                 count=1, flags=re.MULTILINE | re.DOTALL)
        if replaced != 1:
            raise ValueError("Studio evaluator template is missing its llm_config block")
        evaluator_name = f"{PREFIX}{evaluator_name}"
        (REGISTRY / evaluator_name).write_text(body, encoding="utf-8")

    manifest = REGISTRY / f"{PREFIX}manifest.hocon"
    lines = [
        "{",
        "    # Generated by scripts/serve_studio.py -- do not edit.",
        "    #",
        "    # Every network here was measured, and is listed worst-last by the",
        "    # fitness it earned. Ask them all the same question: that comparison",
        "    # is the result this project exists to produce, and reading it off a",
        "    # table is not the same as watching two topologies answer.",
        *entries,
    ]
    lines += [
        "",
        "    # Measures any of the networks above on request, from the chat panel.",
        "    # Public here because this UI is the operator's own; every request is",
        "    # paid, and ESP_EVAL_MAX_RUNS caps them for the life of the server.",
        f'    "{evaluator_name}": {{"serve": true, "public": true}},',
    ]
    if include_optimizer:
        lines += [
            "",
            "    # Private, as in the deployed manifest. Poking it starts a",
            "    # real evaluation, which is about 165 paid model calls.",
            '    "optimizer.hocon": {"serve": true, "public": false},',
        ]
    lines += ["}", ""]
    manifest.write_text("\n".join(lines), encoding="utf-8")

    # Every measured network has to reach the UI under a name of its own. A
    # name collision used to lose two of them to an overwrite, which is exactly
    # the kind of quiet shortfall this project keeps finding. The rank keeps the
    # files apart now, but two networks a person cannot tell apart by name are
    # the same failure one step later, so the names are checked, not the files.
    if len(set(names)) != len(records) or len({p.name for p in written}) != len(records):
        raise SystemExit(
            f"{len(records)} networks produced {len(set(names))} distinct "
            "names -- refusing to serve a manifest that has lost one")
    return written, manifest


def main() -> int:
    bootstrap()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", type=int, default=0,
                        help="serve only the N best networks (default: all)")
    parser.add_argument("--no-optimizer", action="store_true",
                        help="leave the optimiser out of the manifest")
    parser.add_argument("--enable-optimizer", action="store_true",
                        help="explicitly include the private optimizer (may spend API credit)")
    parser.add_argument("--scratch", type=Path, help="Empty directory for temporary manifests")
    args = parser.parse_args()
    global REGISTRY
    if args.scratch:
        import shutil
        if not args.scratch.is_dir() or any(args.scratch.iterdir()) or args.enable_optimizer:
            parser.error("Scratch mode requires an empty directory and no optimizer")
        REGISTRY = args.scratch.resolve()
        shutil.copyfile(ROOT / "registries/evaluator.hocon", REGISTRY / "evaluator.hocon")
    if args.no_optimizer and args.enable_optimizer:
        parser.error("Choose one optimizer mode")

    records = measurements.load()
    if not records:
        raise SystemExit(
            "nothing measured, so there is nothing to serve -- the committed "
            "measurements in tests/fixtures/cache are missing")
    if args.top:
        records = records[:args.top]

    written, manifest = write(records, include_optimizer=args.enable_optimizer,
                              heldout=True)

    pair = sorted(REGISTRY.glob("h[0-9]_*.hocon"))
    if pair:
        print(f"The held-out head-to-head, at {paid.WINNER_SEARCH_RESULTS} documents a "
              "search as judged:\n")
        for path in pair:
            print(f"      {path.stem}")
        print()
    print(f"{len(written)} measured network(s) rendered into "
          f"{REGISTRY}/:\n")
    for rank, (record, path) in enumerate(zip(records, written, strict=True),
                                          start=1):
        print(f"  {rank:>2}. {path.stem:32} "
              f"fitness {record.fitness:+.4f}  acc {record.accuracy:.4f}  "
              f"{record.tokens:>8,} tokens  {record.agents} agent(s)")

    print(f"\n  manifest: {manifest}")
    print("\nOpen them in the accelerator UI:\n")
    print(f"  AGENT_MANIFEST_FILE={manifest} \\")
    print(f"  AGENT_TOOL_PATH={ROOT} PYTHONPATH={ROOT} \\")
    print("  nsflow run")
    print("\n  ... then http://localhost:4173 -- or just `make studio`.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
