"""No paid entry point may spend beyond the scope selected by the operator."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from esp.eval.runner import QuotaExhausted
from esp.evolve.loop import Evolution
from esp.genome.seeds import SEEDS
from scripts import run_esp

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("make"), reason="GNU Make required")
@pytest.mark.parametrize("go", ["", "0", "false", "1", "yes", "1 0"])
def test_spending_is_exact_opt_in(go):
    for target in ("pool", "experiment", "headtohead", "replicate", "same-model-run", "trace"):
        cmd = ["make", "-n", target, f"GO={go}"]
        preview = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=True)
        assert ("--go" in preview.stdout) == (go == "1"), target


def test_paid_recipes_use_one_switch():
    text = (ROOT / "Makefile").read_text("utf8")
    assert "$(if $(GO)," not in text
    assert text.count("$(PAID_FLAG)") >= 6
    assert "--seeds-only" in text.split("\nbaseline:\n")[1].splitlines()[0]


def test_baseline_dispatches_exactly_the_seeds(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(Evolution, "_evaluate_real",
                        lambda self, genome, gen, origin: seen.append(origin))
    monkeypatch.setattr(Evolution, "_breed", lambda *a: pytest.fail("unexpected breeding"))
    monkeypatch.setattr(sys, "argv", ["run_esp", "--seeds-only", "--out", str(tmp_path)])
    assert run_esp.main() == 0
    assert seen == [f"seed:{name}" for name in SEEDS]


@pytest.mark.parametrize("late", [False, True])
def test_quota_stop_is_incomplete(monkeypatch, tmp_path, late, capsys):
    def evaluate(self, genome, generation, origin, **kwargs):
        if generation or not late:
            raise QuotaExhausted("dummy")

    monkeypatch.setattr(Evolution, "_evaluate_real", evaluate)
    monkeypatch.setattr(Evolution, "_breed", lambda *a: [(None, "dummy")])
    monkeypatch.setattr(Evolution, "_parents", lambda self: [])
    monkeypatch.setattr(run_esp, "bootstrap", lambda: None)
    monkeypatch.setattr(sys, "argv", ["run_esp", "--out", str(tmp_path)])
    if late:
        monkeypatch.setattr("esp.evolve.loop.Evolution",
                            lambda **kw: Evolution(select="random", **kw))
    assert run_esp.main() != 0
    assert json.loads((tmp_path / "history.json").read_text())["stopped_early"]
    assert "incomplete" in capsys.readouterr().err.lower()
