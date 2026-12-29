"""The optimizer and adoption share one live population and one writer."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from apps.optimizer import run_optimizer
from esp.eval import corpus_tool, measurements, runner
from esp.genome.seeds import SEEDS
from esp.service import coded_tools, optimizer, preflight, state
from esp.service.state import ServiceState
from scripts.adopt_measurements import adopt


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    monkeypatch.setattr(state, "STATE_DIR", tmp_path)
    monkeypatch.setattr(preflight, "STATE_DIR", tmp_path)
    monkeypatch.setenv("AGENT_TOOL_PATH", str(tmp_path))
    monkeypatch.setenv("GOOGLE_API_KEY", "AQ.EXAMPLE-not-a-real-key-0000000000000000000000000000")
    monkeypatch.setattr(preflight, "verify_key", lambda *_: pytest.fail("network probe"))
    monkeypatch.setattr(optimizer, "evaluate", lambda *_: pytest.fail("unexpected dispatch"))
    return tmp_path


@pytest.fixture
def source(deployment, monkeypatch):
    """A real cache entry written by the runner with offline answers."""
    def run_suite(path, tasks, *, benchmark):
        rows = [runner.TaskResult(t.task_id, t.hops, True, 1, t.answer) for t in tasks]
        return runner.SuiteRun(rows, 1000, 0.01, 17)

    monkeypatch.setattr(runner, "run_suite", run_suite)
    monkeypatch.setattr(runner, "NETWORK_DIR", deployment / "networks")
    monkeypatch.setattr(runner, "CACHE_DIR", deployment / "source")
    genome = next(iter(SEEDS.values()))()
    runner.evaluate(genome)
    return runner.cache_path_for(genome).parent


def test_one_writer_through_slow_evaluation(deployment, source, monkeypatch):
    started, finish = Event(), Event()
    calls = []

    def evaluate(genome):
        calls.append(genome.genome_hash())
        started.set()
        if len(calls) == 1:
            assert finish.wait(timeout=15)
        return runner.evaluate(genome)

    monkeypatch.setattr(optimizer, "evaluate", evaluate)
    with ThreadPoolExecutor() as pool:
        first = pool.submit(optimizer.wake, max_evaluations=1)
        try:
            assert started.wait(timeout=15)
            now = state.time.time()
            monkeypatch.setattr(state.time, "time", lambda: now + 7200)
            assert not optimizer.wake(max_evaluations=1).acquired
            with pytest.raises(SystemExit, match="busy"):
                adopt(deployment, deployment / "cache", source, force=True)
            with pytest.raises(BlockingIOError):
                ServiceState().save()
            assert not (deployment / "state.json").exists()
        finally:
            finish.set()
        assert first.result().evaluated == 1
    saved = ServiceState.load()
    assert len(calls) == saved.wakes == len(saved.evaluated) == 1
    assert saved.seen() == set(calls)


def test_historical_fixtures_are_replay_only(deployment):
    assert len(measurements.load()) == 12
    with pytest.raises(SystemExit, match="replay-only"):
        adopt(deployment, deployment / "cache")
    assert not (deployment / "state.json").exists()
    assert not (deployment / "cache").exists()


def test_live_adoption_and_changed_settings(deployment, source, monkeypatch):
    cache = deployment / "cache"
    assert adopt(deployment, cache, source) == (1, 1)
    monkeypatch.setattr(runner, "CACHE_DIR", cache)
    genome = next(iter(SEEDS.values()))()
    assert runner.evaluate(genome).from_cache
    population = ServiceState.load()
    assert population.seen() == {genome.genome_hash()}
    assert population.best().genome_hash == genome.genome_hash()
    before = (deployment / "state.json").read_bytes()
    monkeypatch.setattr(corpus_tool, "MAX_RESULTS", corpus_tool.MAX_RESULTS + 1)
    assert not population.seen()
    assert population.best() is None
    with pytest.raises(SystemExit, match="replay-only"):
        adopt(deployment, cache, source, force=True)
    assert "input" in optimizer.wake().stopped_because
    assert (deployment / "state.json").read_bytes() == before


def test_two_entry_points_refuse_the_same_foreign_population(
        deployment, source, monkeypatch, capsys):
    adopt(deployment, deployment / "cache", source)
    path = deployment / "state.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["evaluated"][0]["model"] = "claude-haiku-4-5"
    path.write_text(json.dumps(raw), encoding="utf-8")
    before = path.read_bytes()
    monkeypatch.setattr(sys, "argv", ["run_optimizer.py"])
    assert run_optimizer.main() == 1
    assert "population provider" in capsys.readouterr().err
    scheduled = json.loads(coded_tools.RunWake().invoke({}, {}))
    assert "population provider" in scheduled["stopped_because"]
    assert scheduled["evaluated_this_wake"] == 0
    assert "best" not in scheduled
    assert path.read_bytes() == before


def test_unreadable_state_is_not_repaired_by_a_scheduled_wake(deployment):
    path = deployment / "state.json"
    path.write_bytes(b"{")
    scheduled = json.loads(coded_tools.RunWake().invoke({}, {}))
    assert "unreadable" in scheduled["stopped_because"]
    assert path.read_bytes() == b"{"
