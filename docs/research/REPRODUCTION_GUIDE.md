# Local reproduction

Extract the complete source ZIP and open PowerShell in the directory containing pyproject.toml. Python 3.12 was used for the recorded run. The allocation lab needs only the Python standard library and this repository. The same module commands work with a Python 3.12 interpreter on Linux. Use a new output directory for an independent replay.

```powershell
$env:ESP_NO_DOTENV = '1'
python -m esp.review --help
python -m esp.review validate 01003
python -m esp.review run 01003 --case 601100
python -m esp.review benchmark --out runs/check
python -m research.check_evidence
python -m research.reconcile
python -m esp.decision_recovery
python -m esp.review serve --out experiments/allocation --fallback-port
```

Open the address printed by the server and stop with Ctrl+C. The default port is 8765.
With --fallback-port the reviewer chooses a free local port if the requested one is busy.
On Windows, Start-ESP09.cmd enables this automatically. The other launchers still target the original ESP project.

## Verification

- The fresh runs/check/summary.json should contain digest `5a0e1cc8a20562021c503fb883b85e9f2a69cf0676ca6afebaf2e0a557743398`. Repeating the command verifies and reuses completed seed files. A changed source hash or invalid record is refused. Use a new directory for changed parameters. No partial seed is reused.
- The evidence checker enumerates 256 subsets for every job and verifies the packaged decisions, scores and digest. It writes experiments/diagnostics.json. Research reconciliation uses frozen original reports from research/esp09/reference and writes research/esp09/comparison.json.
- In Decisions, choose seed 601 and round 1. Open 01300 to run a case. Change a parent, select a worker to fail and retry with budgets zero and one. Reproduce launches an eight-round local seed in an interactive subfolder. Export links save JSON. Use a writable copy of the repository.
- Fixed source checksums detect accidental changes. Treat the working directory and checkpoints as trusted local files. There is no remote authentication, shared tenant isolation or network deployment support.

## Full environment only

Follow [the full setup guide](../REVIEWER.md) for the original model-dependent tests. The Windows installation requires C++ build tools and native headers for the pinned Pillow source. Never swap in a different binary silently. Use a clean Git checkout for the full suite. A source archive omits Git metadata. No API key is required for these checks.

```powershell
python -m pytest tests -q
python -m research.historical
foreach ($s in 42,43,44) { python -m scripts.three_way --simulate --seed $s }
python -m research.reconcile
python -m esp.review export 01003 | Set-Content -Encoding utf8 sample.hocon
python -m esp.review import sample.hocon
python -m neuro_san.client.hocon_validator_cli sample.hocon
python -m research.neuro_probe
```

The historical script regenerates simulated evidence in research/esp09. The three-way runner writes under runs/three-way-v2/simulation. To audit a new version, first compare the generated reports with the saved reference decisions. The reconciliation command intentionally checks the original, frozen references. Never point the simulation at live journals. The SDK echo probe requires o200k_base cached for tiktoken and uses the SDK's mock model.

For browser smoke tests, install Playwright in a separate environment with Chrome and run `python -m research.browser_check screenshots`. Run the Git-dependent suite from a Git checkout.

For the separate [tie-break experiment](TIE_RESULTS.md), run `python -m esp.ties` in a fresh extracted copy. This writes a new experiments/ties set and prints its digest. It does not change the initial benchmark.

For [equal-cost scheduling](SCHEDULE_RESULTS.md), run `python -m research.check_schedule` with
assertions enabled. Then use `python -m esp.schedule --out runs/scheduling-replay` with a fresh
directory. Repeat the command to resume verified seed files after interruption. Compare the full
digest with [the saved summary](../../experiments/schedule/summary.json).

To check [size transfer](TRANSFER_RESULTS.md) without model dependencies, use
`python -m research.check_transfer`. This re-executes the workers and checks prediction
errors, selection misses and disagreement against the reference. To refit the six models
with scikit-learn 1.9.1 in the full environment, use a fresh output path and run
`python -m research.transfer --out runs/transfer-replay.json`. The recorded data digest is
`ad26036991f43966632eda69450e1fc9970ea99271d6fb1c31d63847d0e6fa2c`.
Compare predictions as well as aggregate results if platform floating point differences occur.
