"""Only explicit first legs can start a fresh experiment."""
import io
import json
import tarfile

import pytest

from scripts import experiment_resume as resume


def test_initial_leg_requires_no_predecessor():
    assert resume.validate("1", "", "", "a") is None
    assert resume.validate("2", "91", "a", "a") == 91
    for bad in [("2", "", "a"), ("3", "91", "b"), ("1", "91", "a"), ("0", "", "")]:
        with pytest.raises(ValueError):
            resume.validate(*bad, "a")


def test_verify_and_restore(tmp_path):
    prev = dict(id=91, head_sha="a", event="workflow_dispatch",
                path=".github/workflows/experiment.yml")
    for update in [dict(id=92), dict(head_sha="b"), dict(path="other"), dict(event="push")]:
        with pytest.raises(ValueError):
            resume.verify(prev | update, 91, "a")
    resume.verify(prev, 91, "a")
    archive = tmp_path / "state.tgz"
    with pytest.raises(FileNotFoundError):
        resume.restore(archive, tmp_path)
    with tarfile.open(archive, "w:gz") as out:
        member = tarfile.TarInfo(".esp-cache/a.json")
        member.size = 2
        out.addfile(member, io.BytesIO(b"{}"))
    resume.restore(archive, tmp_path)
    assert (tmp_path / ".esp-cache/a.json").read_bytes() == b"{}"


def test_empty_state_refuses_to_restart(tmp_path):
    archive = tmp_path / "state.tgz"
    with tarfile.open(archive, "w:gz"):
        pass
    with pytest.raises(ValueError):
        resume.restore(archive, tmp_path)


def test_resume_requires_previous_timeout(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for key, value in dict(GITHUB_RUN_ATTEMPT="1", LEG="2", EXPECTED_SHA="a",
                           PREDECESSOR="91", GITHUB_SHA="a").items():
        monkeypatch.setenv(key, value)
    (tmp_path / "previous-run.json").write_text(json.dumps(dict(
        id=91, head_sha="a", event="workflow_dispatch", path=".github/workflows/experiment.yml")))
    folder = tmp_path / "state-restore"
    folder.mkdir()
    receipt = folder / "receipt.json"
    for leg, code in [(2, 124), (1, 1), (1, 0)]:
        receipt.write_text(json.dumps(dict(leg=leg, sha="a", run=91, exit_code=code)))
        with pytest.raises(ValueError):
            resume.main()
    receipt.write_text(json.dumps(dict(leg=1, sha="a", run=91, exit_code=124)))
    with pytest.raises(FileNotFoundError):
        resume.main()
    with tarfile.open(folder / "experiment-state.tgz", "w:gz") as out:
        member = tarfile.TarInfo(".esp-cache/a.json")
        member.size = 2
        out.addfile(member, io.BytesIO(b"{}"))
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    with pytest.raises(ValueError):
        resume.main()
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    from esp.eval import runner
    from esp.eval.suites import SELECT
    from esp.genome.seeds import SEEDS

    monkeypatch.setattr(runner, "CACHE_DIR", tmp_path / ".esp-cache")
    with pytest.raises(ValueError, match="calibration"):
        resume.main()

    def offline(path, tasks, *, benchmark):
        rows = [runner.TaskResult(t.task_id, t.hops, True, 1, t.answer) for t in tasks]
        return runner.SuiteRun(rows, 1000, 0.01, 17)

    monkeypatch.setattr(runner, "NETWORK_DIR", tmp_path / "networks")
    monkeypatch.setattr(runner, "run_suite", offline)
    designer = SEEDS["designer_shaped"]()
    runner.evaluate(designer, SELECT)
    path = runner.cache_path_for(designer, SELECT)
    with tarfile.open(folder / "experiment-state.tgz", "w:gz") as out:
        out.add(path, arcname=str(path.relative_to(tmp_path).as_posix()))
    path.unlink()
    monkeypatch.setattr(runner, "run_suite", lambda *a, **k: pytest.fail("paid dispatch"))
    resume.main()
    assert runner.evaluate(designer, SELECT).from_cache


def test_workflow_keeps_one_budget_across_legs(tmp_path, monkeypatch):
    from esp.service import attempt_budget as budget

    monkeypatch.setenv(budget.ENV, str(tmp_path / "attempts.sqlite3"))
    with pytest.raises(budget.Unavailable):
        resume.prepare_budget("2", "1")
    for bad in ["", "-1", "0", "inf"]:
        with pytest.raises(ValueError):
            resume.prepare_budget("1", bad)
    resume.prepare_budget("1", "2")
    budget.reserve()
    resume.prepare_budget("2", "2")
    assert budget.status()["remaining"] == 1
    with pytest.raises(ValueError):
        resume.prepare_budget("2", "3")
    assert budget.status()["remaining"] == 1
    with pytest.raises(budget.Unavailable):
        resume.prepare_budget("1", "2")
