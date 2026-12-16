"""Budget replay uses only measured children and charges for all seed labels."""
from esp.eval import measurements
from scripts.budget_replay import cohort, replay


def test_fixed_model_replay():
    rows = measurements.load()
    pool = cohort(rows)
    assert len(pool) == 10
    assert cohort(rows[::-1]) == pool
    run = replay(rows, seed=42)
    assert len(set(run["initial"])) == 8
    assert set(run["choices"]) == {"random", "evolution", "guided"}
    for child in run["choices"].values():
        assert child not in run["initial"]
        assert child in {r.genome_hash for r in pool}
    assert run == replay(rows[::-1], seed=42)
