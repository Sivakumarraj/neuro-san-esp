# Three-way Gemini search pilot

Run from the repository root. The plan, status and simulation use no credentials.
The simulation uses synthetic performance and a separate checkpoint directory.

```powershell
$py = Get-Content .esp-python-path
$env:ESP_NO_DOTENV = "1"
& $py -m scripts.three_way
& $py -m scripts.three_way --simulate --seed 42
& $py -m scripts.three_way --status --seed 42
```

## Live execution

First check that the earlier Gemini recovery is complete if following the
pilot sequence. Those answers are excluded from this experiment.

```powershell
& $py scripts/gemini_pairs.py --only-missing-v1 --expect-gaps 31
```

Confirm that the project is on the free tier with billing disabled and that
Gemini 3.5 Flash-Lite is available. The runner cannot inspect Google billing.
Use a private terminal and enter one API key at the hidden prompt.

```powershell
& $py -m scripts.three_way --seed 42 --live --free-tier-confirmed
```

The runner stops on a quota or worker error. Check the error and resume with
the same command after resolving it. Keep the checkout, environment and seed
fixed. Avoid simultaneous runs. Every completed network and question pair
is checkpointed. An interrupted in-flight request may need to be repeated.
Changing seeds starts a separate experiment with a separate quota cost.

## Protocol

- Start all arms from eight common networks. Pin the model and retrieval width
  to gemini-3.5-flash-lite and ten documents. Use the benchmark answer style.
- Evaluate each candidate on S01 through S10. Each arm adds four networks.
- Random search takes an unmeasured sample from a newly generated pool each
  round. Selection ignores observed scores.
- Unguided evolution takes the first viable new mutation. Guided evolution
  ranks candidates using the existing surrogate and measured quality gates.
  Both generate up to twelve proposals from the highest-fitness parents in
  order. If the predictor cannot rank, guided selection uses the first
  candidate and records a fallback.
- Choose each arm's highest search fitness, breaking ties by earliest
  evaluation. Only then score winners on J001 through J020. Fitness uses
  the existing accuracy, token and agent penalties. Compare scores within
  each split. The splits contain different numbers of questions.
- Count identical network and question pairs once across arms. The budget
  matches network evaluations, not provider requests or token use.
  There are at most 260 distinct successful responses. Provider retries
  and failures can cost additional requests.

## Reading the results

The live report is in `runs/three-way-v1/gemini/42/report.json`.
Each arm lists evaluated genome hashes, its winner, and held-out metrics.
Positive guided fitness differences favor the predictor. Positive token
differences indicate greater consumption. Model call totals count reported
successful requests and exclude unmeasured failures. See failures.log for
interruptions and choice files for individual decisions and gated objectives.
Simulation files live under `runs/three-way-v1/simulation/42/`.

A single seed tests feasibility. Reusing a common observed response for
identical winners makes their scores identical by design. A tie or fallback
is evidence to report. Do not claim general superiority from this pilot.
