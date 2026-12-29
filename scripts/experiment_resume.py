"""Check a paid experiment continuation before reusing its saved work."""
import json
import os
import tarfile
from pathlib import Path, PurePosixPath


def validate(leg, predecessor, expected_sha, revision):
    if leg == "1" and not predecessor and not expected_sha:
        return None
    if (leg not in {"2", "3", "4"} or expected_sha != revision
            or not predecessor.isdecimal() or int(predecessor) <= 0):
        raise ValueError("Continuation requires the original revision and predecessor run")
    return int(predecessor)


def verify(run, predecessor, revision):
    if (run["id"] != predecessor or run["head_sha"] != revision
            or run["event"] != "workflow_dispatch"
            or run["path"] != ".github/workflows/experiment.yml"):
        raise ValueError("Experiment predecessor mismatch")


def restore(path, destination):
    roots = ((".esp-cache",), ("results", "experiment"))
    with tarfile.open(path, "r:gz") as archive:
        members = archive.getmembers()
        for member in members:
            parts = PurePosixPath(member.name).parts
            if (not any(parts[:len(root)] == root for root in roots)
                    or ".." in parts or not (member.isdir() or member.isfile())):
                raise ValueError("Experiment archive contains an unexpected member")
        if not any(m.isfile() and m.size and m.name.startswith(".esp-cache/")
                   and m.name.endswith(".json") for m in members):
            raise ValueError("No saved measurements. Refusing to restart paid work.")
        archive.extractall(destination, members=members, filter="data")


def main():
    env = os.environ
    sha = env["GITHUB_SHA"]
    leg = env["LEG"]
    previous = validate(leg, env["PREDECESSOR"], env["EXPECTED_SHA"], sha)
    if env["GITHUB_RUN_ATTEMPT"] != "1":
        raise ValueError("Refusing to rerun a paid leg. Reconcile spending first.")
    if previous is None:
        return
    verify(json.loads(Path("previous-run.json").read_text("utf8")), previous, sha)
    folder = Path("state-restore")
    receipt = json.loads((folder / "receipt.json").read_text("utf8"))
    if receipt != {"leg": int(leg) - 1, "sha": sha, "run": previous, "exit_code": 124}:
        raise ValueError("Expected a timed-out predecessor with the correct leg and revision")
    restore(folder / "experiment-state.tgz", Path.cwd())

    # Every leg begins with this measurement. A cache miss here would silently
    # restart the experiment even if the archive contained other JSON files.
    from esp.eval import runner
    from esp.eval.suites import SELECT
    from esp.genome.seeds import SEEDS

    designer = SEEDS["designer_shaped"]()
    try:
        calibration = runner.read_cached_evaluation(
            runner.cache_path_for(designer, SELECT), designer.genome_hash(),
            runner._input_digest(SELECT))
        if [r.task_id for r in calibration.results] != [t.task_id for t in SELECT]:
            raise ValueError("incomplete selection suite")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError("Missing or incompatible calibration. Refusing to restart.") from exc


def prepare_budget(leg, raw_limit):
    """The workflow archive carries the same counter as the measurement cache."""
    from esp.service import attempt_budget

    if not raw_limit.isdecimal() or int(raw_limit) < 1:
        raise ValueError("Set ESP_EXPERIMENT_DAILY_ATTEMPTS to a positive integer")
    limit = int(raw_limit)
    if leg == "1":
        attempt_budget.initialize(limit)
    elif attempt_budget.status()["limit"] != limit:
        raise ValueError("Daily attempt limit changed between legs")
    attempt_budget.check()


if __name__ == "__main__":
    main()
    prepare_budget(os.environ["LEG"], os.environ.get("ESP_EXPERIMENT_DAILY_ATTEMPTS", ""))
