# Neuro-SAN ESP reviewer guide

## Design review · 23 December 2026

[System design PDF](ESP-System-Design.pdf) · [Editable Word document](ESP-System-Design.docx) ·
[Experiment protocol](THREE-WAY.md)

Does predictor guidance improve the selected network? In simulation, random
search scored 49/60 and both evolutionary methods scored 48/60. The live
Gemini pilot has 365 saved search answers and **zero held-out answers**.
The 2,633 reported calls cover successful answers only. No live winner or
cost advantage has been established.

ESP evaluates Neuro-SAN agent networks and searches for configurations worth
testing under an evaluation budget. Neuro-SAN executes the networks. Studio
shows their graphs and provides a chat interface. ESP records accuracy,
tokens, latency and available cost information.

## First review

Start with the [private browser demo](REVIEWER.md). For a first review, open
`site/index.html` from the checkout. For interactive use follow the
[Windows build setup](REVIEWER.md#start-on-windows) and leave ESP search selected. The eight-way tie in the saved
experiment shows why a predicted score alone cannot justify deployment.
The next experiment should compare ESP with random search at equal cost on unseen tasks.

## Standalone website

From the repository root, after following the [README](../README.md#quick-start)
to set up the Python environment, run:

```bash
ESP_WEB_REPLAY_ONLY=1 python apps/web/serve.py
```

Open `http://localhost:7860`. The site shows the recorded Designer versus ESP
comparison with each question and repeat on one row. The checkbox filters to
different outcomes or missing replies. The replay runs without a key.

To keep a standalone copy, open the replay and save the complete page as HTML.
The replay needs no external scripts or assets. See the [deployment instructions](../deploy/huggingface/README.md)
for packaging the same read-only site on Hugging Face Spaces.

For a private reviewer demo, install `.[openrouter]` to enable all four
providers, set `ESP_WEB_BYOK=1`, `ESP_WEB_REPLAY_ONLY=0` and
`ESP_WEB_TOKEN`, and start the same application. Reviewers select their
provider and a registered network, then enter their own provider key and your
reviewer access token. See [deployment setup](../deploy/huggingface/README.md#reviewer-keys).

## Neuro-SAN Studio

From the same environment, run:

```bash
make studio STUDIO_ARGS=--no-optimizer
```

On native Windows use the environment from the
[PowerShell quick start](../README.md#windows-powershell-without-make).
The manifest below disables the optimizer. The evaluator is still available
and sending messages can use provider credit.

```powershell
& $python scripts/serve_studio.py --no-optimizer
$env:AGENT_MANIFEST_FILE = (Resolve-Path registries/studio_manifest.hocon).Path
$env:AGENT_TOOL_PATH = $PWD.Path
& .\.venv\Scripts\nsflow.exe run
```

[The local verification](proofs/2026-12-13.md) checked the NSFlow home page,
its API ping and all 15 Neuro-SAN connectivity responses. The separate health
probe on port 8081 could not bind on Windows.

Open `http://localhost:4173`. Select the `h1_heldout_2cc4` winner or
`h2_heldout_designer` to inspect its network. These entries show the earlier
held-out comparison with a promoted Researcher. The standalone replay shows
the later C3 experiment, which also used a calculator. Follow the provider setup
in the [README](../README.md#with-a-key) before sending a live message. Studio
and the evaluator use the configured provider when they make model calls.

## Rehearse a pause and restart without a key

Use an empty output directory. For the first invocation, include the two-batch
limit. The expected stop is `batch_limit`. Repeat with that limit removed to
finish, then repeat again to confirm that all 24 chunks are skipped.
The simulated dollar threshold applies to fictitious calls. Keep this output
separate from live measurements.

```bash
export ESP_NO_DOTENV=1 ESP_PROVIDER=gemini ESP_PIN_MODELS=1
export ESP_DEFAULT_MODEL=gemini-3.5-flash-lite ESP_MODEL_TIERS=gemini-3.5-flash-lite
export ESP_SEARCH_RESULTS=10 ESP_MAX_EXECUTION_SECONDS=240
python scripts/headtohead.py --tasks meridian-review --pair review --repeats 1 \
  --chunk-size 1 --budget 0.20 --out runs/review-rehearsal --rehearse --max-batches 2
python scripts/headtohead.py --tasks meridian-review --pair review --repeats 1 \
  --chunk-size 1 --budget 0.20 --out runs/review-rehearsal --rehearse
```

## Resume a free OpenRouter comparison

This example uses the legacy pair. Verify current free model availability,
billing and fallback policy before using live mode. A local budget flag alone
cannot guarantee a zero bill. Use the OpenRouter extra from the README and set `OPENROUTER_API_KEY` in your
secret environment. The command below runs up to two batches per invocation,
with one question per network in each batch. It requires the pinned `:free`
model to be available in OpenRouter's catalog.

```bash
export ESP_PROVIDER=openrouter
export ESP_DEFAULT_MODEL=openrouter/nvidia/nemotron-3.5-lightning:free
export ESP_MODEL_TIERS="$ESP_DEFAULT_MODEL"
export ESP_PIN_MODELS=1
python scripts/headtohead.py --questions 4 --repeats 1 --budget 0 \
  --chunk-size 1 --max-batches 2 --out .esp-cache/free-comparison --go
```

Run the same command and output directory after quota resets. Each recorded
batch is skipped on resume. An intentional pause prints `batch_limit` and
returns exit code 1 until the comparison is complete. A batch can make several
provider calls. The invocation limit caps batches, and OpenRouter enforces
the account's daily request limit. These judge questions have already appeared
in the project and are suitable for checking the execution path.

For a fresh comparison, supply a frozen JSONL file with `--tasks path/to/suite.jsonl`
and use a new `--out` directory. Prepare the questions and expected answers before
reviewing any results. Keep model and search settings fixed across the run.
The CLI saves a `run-manifest.json` with the suite hash, network hashes, provider,
repeats, batch size and run settings. A changed manifest requires a new output
directory. Keep rehearsal and live outputs in separate directories.

The built-in `meridian-review` suite provides twelve new questions on the same
synthetic corpus. It alternates contract comparisons with calculations that
join two incident records to their respective contracts. With `--pair review`,
the two-agent 2cc4 and four-agent Designer use the same configured model and
retrieval width. Their prompts and graph both vary, so this compares complete
network designs. The suite is small and measures one synthetic domain.

## Resume a Gemini Free-tier review

Verify the project is on Google's Free tier and confirm the selected model's
request limits in [AI Studio](https://aistudio.google.com/rate-limit). Save one
project key as `GOOGLE_API_KEY`. The commands below use the local Meridian
corpus tool. They do not invoke Google Search or Maps grounding.

```bash
export ESP_PROVIDER=gemini ESP_DEFAULT_MODEL=gemini-3.5-flash-lite
export ESP_MODEL_TIERS="$ESP_DEFAULT_MODEL" ESP_PIN_MODELS=1
export ESP_SEARCH_RESULTS=10 ESP_RPM=10
export ESP_MAX_STEPS=40 ESP_MAX_EXECUTION_SECONDS=240
export AGENT_TOOL_PATH="$PWD"
python scripts/headtohead.py --tasks meridian-review --pair review --repeats 1 \
  --chunk-size 1 --max-batches 2 --out .esp-cache/gemini-review --budget 0.20 --go
```

This example runs one question on both networks. Resume with the same settings
and output directory, omitting `--max-batches 2` after checking quota. The
`--budget` argument is ESP's accounting threshold using estimated dollar
rates. The Google project's Free tier determines billing. `reported_models`
in new task records preserves any model identities and usage supplied by
Neuro-SAN, alongside the configured model assignments in the run.

## Evidence and limitations

- The November 30 Gemini Free-tier review completed all 24 scored trials on
  `gemini-3.5-flash-lite`. Designer scored 11/12 using 103 calls and 43,952
  tokens. 2cc4 scored 12/12 using 90 calls and 44,508 tokens. The sole
  discordant question favored 2cc4, with a two-sided paired sign-test
  p-value of 1.0. This small study establishes neither an accuracy advantage
  nor a token reduction. See the [run evidence](../results/meridian-review/gemini-2026-11-30.json).
- `make all-four` rebuilds the recorded comparison from committed logs. On
  judge, C3 scored 187/200 and Designer scored 151/188 recorded repeats. The
  Designer had 12 unrecorded repeats. Topology, model assignment and tool access
  varied together. The fresh replication showed a cost reduction, while the
  accuracy comparison was inconclusive. See the [protocol](ALL-FOUR.md).
- A later free OpenRouter pilot compared the Designer seed and an earlier
  pruned champion on four questions with one pinned model. Both scored 4/4.
  The champion used 37,196 tokens versus 27,854 for Designer. The pilot
  verifies live execution and illustrates the variation in token usage.
- `make validate` runs lint, HOCON validation, tests and the deterministic
  offline search. The token predictor failed its shuffled-target baseline and
  the search excludes it from ranking. Replication on another task domain
  and the equal-budget comparison against random search remain open.
