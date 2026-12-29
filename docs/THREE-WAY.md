# Three-way Gemini search pilot

**Checkpoint compatibility.** The December pilot used tree-equivalent revision `0661094` at the 365-answer
snapshot. Keep its original checkout and journals together. The local reviewer integration
changes the worker fingerprint. Use a fresh directory for new runs with the integrated
code. Never modify a manifest to bypass the compatibility check.

This pilot asks whether predictor guidance improves held-out performance
under the same number of network evaluations. Designer and solo are fixed
references. The simulation exercises the pipeline on synthetic outcomes.
It provides no evidence about real model quality.

## Offline rehearsal

Run from the repository root. The default plan, status, simulation and
analysis never request credentials. The measured gates fit many small
models, so each seed can take several minutes.

```powershell
$py = ".\.venv\Scripts\python.exe"
$env:ESP_NO_DOTENV = "1"
& $py -m scripts.three_way
& $py -m scripts.three_way --status --seed 42
foreach ($seed in 42,43,44) {
    & $py -m scripts.three_way --simulate --seed $seed
}
& $py -m scripts.pilot_analysis --simulate --seeds 42 43 44 --output runs/new-pilot-summary.json
```

Status inspects live checkpoints only. Analysis reads completed reports
and checks the mode, seed, grading version and checksums. Omit
`--simulate` from analysis to read completed Gemini reports offline.
Select seeds in advance and include failed or incomplete runs in any
account of the experiment. The analysis refuses missing reports.

## Live execution

Use a billing-disabled free-tier project after checking model availability.
The runner cannot verify billing. In a private terminal, enter a key only
at the hidden prompt. Each seed incurs its own usage.

```powershell
& $py -m scripts.three_way --seed 42 --live --free-tier-confirmed
```

The default cumulative thresholds per seed are `--max-attempts 320`,
`--max-calls 3000` and `--max-tokens 4000000`. Choose positive limits
before starting. Every attempted network and task pair consumes an
attempt, including interruptions. Before another request starts the
runner checks reported calls and tokens from successful responses.
One request can cross either threshold. Provider retries and failures
may consume unreported usage. These thresholds cannot guarantee a
billing cap.

On failure the runner stops. Inspect the last attempt file, resolve
the issue, and repeat the command with the same checkout, environment,
limits and seed. A hard interruption may require repeating a request.
Exhausting a threshold blocks further attempts for that run. Files live
under `runs/three-way-v2/{simulation,gemini}/{seed}/`. The manifest
binds the code, corpus, tasks, grading protocol, model, limits and starts.
Checksums detect accidental edits. Keep this directory private because
it contains model answers. Historical trials are excluded.

## Protocol

1. Pin every network to Gemini 3.5 Flash-Lite, retrieval width ten and
   the answer-only benchmark. Score all eight starts, including Designer
   and solo, on S01 through S10.
2. Each arm adds one new network per round for four rounds. Random search
   draws from a fresh bred pool independently of fitness. Both evolutionary
   arms propose up to twelve valid mutations in descending parent fitness
   order. Unguided evolution chooses the first. Guided evolution uses
   measured cross-validation and permutation gates, then chooses the
   highest predicted fitness. If ranking is unavailable it takes the first
   and records a fallback. Tied ranks choose the earliest proposal.
3. Each arm freezes its highest search fitness winner, breaking ties
   by earliest measurement. Evaluate the three winners and two fixed
   controls on J001 through J020. Each task pair reverses network order
   and the first position rotates between pairs. Identical genome and
   task pairs reuse a single response across arms within a seed.
4. Each search sees twelve networks and 120 search answers. The maximum
   is 200 unique search responses plus 100 held-out responses. Actual
   provider calls and token usage vary by network. Fitness subtracts
   0.06 times the split token count divided by 300,000 (ratio capped at
   one) and 0.02 times reachable agents divided by nine from accuracy.
   Compare values within a split because split sizes differ.

## Reading the reports

`report.json` lists measured search outcomes, candidate hashes, training
history, gates, predictions, selected indices, winners, held-out answers
scored as booleans, usage and failure counts. The paired analysis uses
one guided minus comparator difference per seed. Positive accuracy and
fitness differences favor guidance. Positive token and model call
differences indicate more consumption. The same questions recur across
seeds, and identical finalists necessarily tie. The primary fitness comparison
uses an exact two-sided sign test across seeds, dropping ties. Holm
adjustment covers all four comparisons. The unadjusted 95% exact interval
estimates win probability conditional on a decisive seed. All ties give
no interval. These diagnostics assume independent draws of search seeds
on a fixed question set. The synthetic example cannot establish a live
advantage or generalization to new domains.

Sensitivity rescales both penalties together to zero, half and double.
It counts changes to the winner within each observed search history and
rescores the original held-out finalists. It does not replay alternative
searches or infer held-out scores for unjudged networks.

## Resuming the local free-tier pilot

On a Windows desktop with Tk and Pacific time zone data, use the tested
checkout and its existing virtual environment. Do not run another launcher
for the same seeds. Confirm that each original project has billing disabled.
Run this from the repository root.

```powershell
$env:ESP_NO_DOTENV = "1"
$env:PYTHON_DOTENV_DISABLED = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
Start-Process -FilePath .\.venv\Scripts\pythonw.exe -ArgumentList '-m','scripts.pilot_session'
```

Enter one key per original project in seed order, then resume all three.
Keep the window open. With Windows storage selected, the launcher saves
the ordered keys as a single Windows Credential Manager generic credential
named `NeuroSanESP/Gemini/three-way-v2/42-43-44` using pywin32. Leave all
three fields blank on restart to reuse it. Confirm billing each time.
Other processes running as the same Windows user may access the entry.
To replace it, enter all three keys again with storage selected. To forget
it, remove that entry in Windows Credential Manager. Unchecking storage
prevents a new write and does not erase an existing entry.
The program does not check project identity, billing or remaining quota.

The desktop launcher adds a retry policy after the first 137 live responses.
Describe this change in any analysis. Each seed uses the original runner,
manifest, 90-second execution budget, grading and cumulative limits. A timeout
stops the current attempt. After a cooldown of 65, 130 or 195 seconds the
runner reloads the journal and retries only an unfinished evaluation. The
first rate-limit failure waits 90 seconds. Further rate limits and explicit
quota stops wait until 00:02 Pacific. A pair stops after five transient
failures, including earlier timeouts and quota failures. No key rotation,
answer substitution or task skipping occurs. Each attempt counts toward the
original cap. Failed calls may consume unreported tokens and requests.

After 219 saved responses, the desktop supervisor added one recovery
attempt per network and question for provider errors, agent exceptions
or interruptions as a group. The cooldown is 90 seconds. A second such
failure stops for review, including across restarts. An interruption
requires restarting the launcher. The pilot retains its earlier results,
so report this policy change alongside the earlier timeout change.

A stopped seed is incomplete. Do not rank methods from unfinished runs.
Elapsed time and retry costs cannot be treated as matched across seeds.
New journals record the failure time. Restarts use the same per-pair delay as a running
supervisor. Older entries use the original file modification time.
