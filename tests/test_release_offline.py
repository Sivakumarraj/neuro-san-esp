"""Checks for the frozen offline release path."""
import pytest

from esp.eval.suites import SELECT
from esp.genome.seeds import SEEDS
from esp.surrogate.per_question import Observed, QuestionPredictor


@pytest.mark.parametrize("n", [1, 8])
def test_no_success_stays_zero(n):
    genome = SEEDS["solo"]()
    observed = Observed(genome, {q.task_id: False for q in SELECT[:5]}, 0.0)
    predictor = QuestionPredictor().fit([observed] * n, SELECT[:5])
    mean, _ = predictor.accuracy([genome], SELECT[:5])
    assert mean[0] == 0


def test_refuse_unconfirmed_live_command():
    from scripts import esp_cli
    with pytest.raises(SystemExit):
        esp_cli.main(["benchmark", "--live"])


def test_read_historic_grader_without_new_calls(tmp_path):
    from scripts import gemini_pairs as gp
    spec = dict(task_id="F21", network="designer", grader_hash="new")
    old = dict(spec, grader_hash=gp.FROZEN_V2_GRADER)
    gp.checkpoint_path(tmp_path, old).write_text("{}")
    assert gp.resolve_checkpoint(tmp_path, spec, False)[1] == old
    with pytest.raises(SystemExit):
        gp.resolve_checkpoint(tmp_path, spec, True)


def test_closed_archive_before_prompt(monkeypatch, tmp_path):
    import json
    import sys

    from scripts import gemini_pairs as gp

    archive = tmp_path / "runs/gemini-v2"
    archive.mkdir(parents=True)
    (archive / "F21-designer-abc.json").write_text(
        json.dumps({"grader_hash": gp.FROZEN_V2_GRADER}))
    monkeypatch.setattr(gp, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["pairs", "--free-tier-confirmed"])
    with pytest.raises(SystemExit, match="Frozen v2"):
        gp.main()


def test_cli_environment_drops_credentials(monkeypatch):
    from scripts.esp_cli import environment
    monkeypatch.setenv("GOOGLE_API_KEY", "dummy")
    monkeypatch.setenv("ESP_WEB_TOKEN", "dummy")
    env = environment()
    assert "GOOGLE_API_KEY" not in env and "ESP_WEB_TOKEN" not in env
    assert env["ESP_NO_DOTENV"] == "1"
