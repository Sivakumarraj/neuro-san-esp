# Serving the optimiser

For the private interactive browser app, follow the [reviewer guide](docs/REVIEWER.md).
The Windows launcher opens the page without scheduling any optimizer jobs.

The optimiser is an **event-invoked** agent network: there is no user on the
other end and no request to answer. neuro-san fires it on a schedule, it spends
what the day's provider budget allows, writes down where it got to, and stops.

Verified end to end against **neuro-san 0.6.95** on Python 3.12 — the transcript
of that run is in [What verification means here](#what-verification-means-here) below.

## Requirements

Python **3.12+**. The neuro-san server imports `asyncio.eager_task_factory`,
which does not exist on 3.11. The ESP library itself runs on 3.10+; only the
server needs 3.12.

```bash
python3.12 -m venv .venv
./.venv/bin/pip install -e ".[dev]"
```

Native Windows Python uses `msvcrt` for the optimizer lease. See the
[PowerShell quick start](README.md#windows-powershell-without-make).
For the Bash commands above and GNU Make targets, use Linux or WSL with
a separate checkout and virtual environment. POSIX uses `fcntl`.

For a new OpenRouter development environment, install `.[dev,openrouter]`
in one pip command so the resolver sees both the SDK and ESP's runtime pins.
Set `ESP_PROVIDER=openrouter` and `OPENROUTER_API_KEY` in the environment or
the repository's untracked `.env`. To use only the free route, set
`ESP_DEFAULT_MODEL=openrouter/free`, `ESP_MODEL_TIERS=openrouter/free`, and
`ESP_PIN_MODELS=1`. Free routes have quota limits and can select different
underlying models across requests. `make studio` reads `.env` as data. Open
Studio on `http://localhost:4173` from Windows after it starts in WSL.

For a named OpenRouter model, set `ESP_DEFAULT_MODEL=openrouter/openai/gpt-5.4-nano`
to send the catalog ID `openai/gpt-5.4-nano` through the OpenRouter driver. Set
`ESP_MODEL_TIERS` to the same value and `ESP_PIN_MODELS=1` for a single-model
comparison. Named models can bill your account.

When `ESP_WEB_TOKEN` is set, include `Authorization: Bearer <token>` on live Web
requests and measurement-result polling. The browser attaches the configured
token to both. After an OpenRouter daily free-model quota error, the evaluator
stops dispatching new questions and waits for work already in flight. Web
reports retain finished answers and label undispatched questions as
`unattempted`. The partial report stays out of ranking and the fitness cache.

## Layout the framework expects

Coded tools are resolved as fully-qualified classes from `PYTHONPATH`, with
`AGENT_TOOL_PATH` pointing at the root they hang from. This repository puts the
tools inside the library itself rather than in a sibling directory:

```hocon
"class": "esp.service.coded_tools.RunWake"
```

so both variables point at the repository root:

```bash
export AGENT_TOOL_PATH=$PWD
export PYTHONPATH=$PWD
```

## Run it

```bash
export AGENT_MANIFEST_FILE=$PWD/registries/manifest.hocon
export AGENT_TOOL_PATH=$PWD
export PYTHONPATH=$PWD
export ESP_STATE=$PWD/state          # population and budget live here
export ANTHROPIC_API_KEY=...         # or OPENAI_API_KEY / GOOGLE_API_KEY

export ESP_ATTEMPT_DB=$ESP_STATE/attempts.sqlite3
mkdir -p "$ESP_STATE"
# On a new installation only, initialize spending in the paused state.
python -m esp.service.attempt_budget --init 0
# Choose an approved daily limit as described below before starting the service.
python -m scripts.budgeted_server
```

The server logs `Found 1 periodic agent interactions` at startup. That line is
the whole deployment: from then on it fires `optimizer` on the cron in
`registries/manifest.hocon` with `user_id: system`, with no client connected.

### Check the configuration first

```bash
python apps/optimizer/run_optimizer.py --check
```

```text
  [ok  ] provider key: set, ANTHROPIC_API_KEY, from the environment
  [ok  ] model provider: claude-haiku needs ANTHROPIC_API_KEY
  [ok  ] model tiers: claude-haiku, claude-sonnet
  [ok  ] AGENT_TOOL_PATH: /srv/neuro-san-esp
  [ok  ] PYTHONPATH: /srv/neuro-san-esp
  [ok  ] state directory writable: /srv/neuro-san-esp/state
  [ok  ] designer demo mode: off
```

A wake **refuses to start** if any of those fail. That is deliberate and it is
the cheaper failure: a misconfigured evaluator does not crash, it scores every
candidate zero and the cache keeps that answer forever, so the search is taught
that good topologies are bad. Both real instances of this in the project's
history were configuration, not logic — a missing `AGENT_TOOL_PATH` once made a
probe report every healthy model as BROKEN.

### One wake, without a server

```bash
python apps/optimizer/run_optimizer.py
```

Same code path, no gRPC, no HTTP. Use it under `cron`, a Kubernetes `CronJob`, a
systemd timer, or by hand. Exit codes are meant for a scheduler:

| Code | Meaning |
| --- | --- |
| `0` | did something, **or correctly did nothing** |
| `1` | could not run at all (the preflight failed, e.g. no key for the configured model) |

A declined lease is exit `0`. A scheduler overlapping a wake that is still
evaluating is normal operation, not a failure.

## Configuration

| Variable | Default | What it does |
| --- | --- | --- |
| `ESP_STATE` | `state` | population, per-day spend, exhausted models, lease |
| `ESP_OPTIMIZER_CRON` | `0 * * * *` | overrides the schedule in the manifest |
| `ESP_CACHE` | `.esp-cache` | cache entries require matching genome and evaluation inputs |
| `ESP_RENDERED_NETWORKS` | `.esp-networks` | where candidates are rendered as HOCON; kept apart from `ESP_NETWORKS`, the operator's own networks |
| `ESP_WORKERS` | `4` | task-level parallelism inside one candidate |
| `ESP_MAX_EXECUTION_SECONDS` | `600` | per-agent budget; **must** cover queueing in the rate limiter, not just thinking |

### Why hourly, and not more often

A wake evaluates at most three candidates, about 500 model calls. The schedule
was set on Google's free tier, where a model's daily cap buys about three
candidates, so a faster cron only produced wakes that found the budget spent.
**The cadence is set by what the provider allows, not by how often we would
like news.** On a paid key the limit is your spend, not a cap: raise both the
cron frequency and `MAX_PER_WAKE` in `esp/service/optimizer.py` together —
raising one alone does nothing — and set `ESP_RPM` to your account's
per-minute limit.

## Measurement history

On the normal web command, `GET /health` reports process liveness and
`GET /ready` reports whether job history initialized and has stayed available.
The latter returns 503 after a history failure or an invalid spending ledger.
It does not contact providers. Back up the ledger with its `.initialized` marker.
A missing file after initialization blocks paid work. If an entire volume disappears,
the service cannot distinguish that loss from a first start. Check the mount before restart.

The normal web command uses one Uvicorn worker. Keep one process per state
directory, including during upgrades. Mount persistent local storage. Stop
the old process before starting its replacement. A second instance could
mistake active jobs for interrupted ones and split daily limits.

| Setting | Behavior |
| --- | --- |
| `ESP_STATE` | Location of `jobs.sqlite3`. The CLI defaults to the repository's state directory. |
| `ESP_WEB_SPEND_FILE` | Overrides the daily counter file. If only this path is set, the database goes beside it. |
| `ESP_WEB_TOKEN` | Shared bearer token for live actions and report lookup. Require it on private deployments. |
| `ESP_WEB_HOST` | Defaults to loopback. The reviewer image explicitly binds all container interfaces. Keep the host port private. |

The CLI defaults to `web_spend.json` inside the state directory. An embedded
`build_app()` with neither state setting keeps jobs in memory. Replay and
reviewer-key mode never open the measurement database.

1. POST `/api/measure` validates the request, reserves a job, then records
   spend before starting work. A failed history or counter write blocks startup.
2. GET `/api/jobs/{id}` returns a detached snapshot. Bookmark the page's
   private report link. Opening it cannot submit a measurement.
3. On restart, running jobs become errors. Completed networks, counts and
   reported quota failures survive. In-flight answers may be lost. Counted
   reservations stay charged against the local limit. Check actual usage
   before explicitly starting a replacement.
4. Keep the latest 50 terminal jobs by creation order. Save important reports
   independently. A missing or expired ID returns 404. For a 503, stop new work,
   check disk space and permissions, and restore a consistent backup if needed.

These files can contain submitted text and model replies. Restrict their
permissions. Stop the service before backing up or restoring the entire
directory and any external counter file. Verify the recovered reports and
counter against the provider ledger. History and counters use separate writes.
This setup has no multi-host coordination, individual identities or tenant isolation.

## State, and what survives a restart

`$ESP_STATE/state.json` holds everything a wake needs to continue: the
population, which models are spent *today*, and the wake counter. It is written
after **every single candidate**, not per generation, and written atomically
(temp file, then rename).

That is not defensive coding, it is the operating assumption. A wake is
*expected* to be cut short by an exhausted quota rather than to finish, and an
interruption after an eight-minute evaluation must not throw that evaluation
away.

**Mount it.** `compose.yaml` puts it on a named volume. A container that loses
this directory loses weeks of accumulated population and starts again from the
seeds — the provider budget is what makes that expensive, not the compute.

The optimizer holds an OS writer lock through local preflight, evaluation and
every save. Adoption takes the same lock. The OS releases it on process exit.
The lease metadata is diagnostic. Never remove the guard file while a writer is active.
Use one host with local storage. For changed inputs or legacy state, preserve the old
directory and set a new `ESP_STATE`. Stop all earlier versions before upgrading.

## Paid runs and recovery

For plan-capable Make targets, pass `GO=1` on the command line only after reviewing
the plan. Other values leave those targets in planning mode. Commands such as
`make baseline`, `make search` and a scheduled wake are explicitly paid operations.
The baseline evaluates the three seeds only. An incomplete batch exits nonzero.

A head-to-head budget is an estimate checked before each batch. Enforce hard limits
at the provider. On a daily quota stop, inspect saved partial results and reconcile
known and unknown charges before resuming. Completed questions stay recorded.
A threshold overrun returns a failure. Keep each log with its matching manifest.
Changed tasks, repeats or network identities require a new output directory.

A new paid workflow starts explicitly at leg 1. Continuations require the original
commit, previous run ID and its matching archive. If state is missing or the branch
has moved, stop and inspect the records. Never start a fresh leg as a retry.

## Operator spending controls

Export `ESP_ATTEMPT_DB` as an absolute path on a persistent local disk in every
operator-funded process. Use the same file for the server, web app, batch commands
and optimizer. The budget CLI reads the process environment directly. Initialize
it once. These commands inspect usage, enable an example allowance of 20 attempts
per UTC day and pause new attempts again.

```bash
python -m esp.service.attempt_budget --status
python -m esp.service.attempt_budget --set-limit 20
python -m esp.service.attempt_budget --set-limit 0
```

Changing a limit preserves prior usage. Calls already in flight can finish.
SQLite serializes reservations before each wrapped model attempt, including ESP
retries. Failed calls retain their reservations. A missing, unreadable, invalid or
future-dated counter stops new dispatches. Preserve the database during upgrades.
If it is lost, keep the service paused and reconcile provider usage before recovery.
Do not recreate a spent database to restart a worker.

One reservation counts a wrapped model operation. A driver that delegates to a
stream may reserve twice. Internal provider SDK retries, direct calls outside ESP,
other hosts and separate workflows can produce different usage. Set enforceable
provider-side limits separately. Keep free-tier projects isolated. A standalone
process without `ESP_ATTEMPT_DB` retains the original local behavior. The reviewer
uses the visitor's key and its own per-question allowance.

The operator web entry point requires `ESP_WEB_TOKEN` and an initialized database
when binding beyond loopback. Keep a single web worker. On exhaustion, new paid
requests return 429 and readiness returns 503. Liveness stays available.
Run `python -m scripts.load_check --requests 500 --concurrency 8` for a local
HTTP rehearsal with a simulated provider and an isolated temporary ledger.

The manual GitHub experiment also requires the repository variable
`ESP_EXPERIMENT_DAILY_ATTEMPTS` set to a positive integer. Each independent first
leg starts a new budget. Continuations restore the database from the predecessor
archive and reject changed limits. Treat a new first leg as a separate approval.

## In a container

```bash
# Only the first time, on the shared esp-state volume
docker compose run --rm wake python -m esp.service.attempt_budget --init 0
docker compose run --rm wake python -m esp.service.attempt_budget --status
# Set an approved allowance with --set-limit before enabling the schedule
docker compose up -d optimizer
docker compose logs -f
```

## What the agent is allowed to do

Nothing that matters. The model never chooses a candidate and never spends
budget — the surrogate and the mutation operators do that, in code, from
measured fitness. It has exactly two tools:

- `RunWake` — runs the wake and returns a finished measurement as JSON. It
  ignores its arguments, so the model cannot direct it.
- `ReportFinding` — drafts an operator-facing note. It cannot send it anywhere.

There is no tool that deletes and no tool that reaches outside the process. An
unattended process that wakes every hour should not be able to do anything
irreversible or outward-facing, and this one cannot.

It is also instructed to stay **silent** unless something improved. Most wakes
find nothing, and a service that announces every wake trains its operator to
ignore it — and then the one wake that matters is ignored too.

### The evaluator agent

`registries/evaluator.hocon` has the opposite arrangement, because choosing what
to measure is its job. Its model does pick networks, but only from the ones the
deployment already knows: the committed twelve and any HOCON an operator places
in `ESP_NETWORKS`. A path or a network definition from a chat message is never
accepted, since a network names Python classes to import. It has two tools:

- `ListNetworks` lists what can be measured, with the scores recorded for each.
- `MeasureNetworks` puts the same questions to up to four of them. Every run is
  a paid model call, so a request that would pass `ESP_EVAL_MAX_RUNS` (68 by
  default, per server process) is refused before anything is asked.

The deployed manifest leaves it unlisted unless `ESP_EVALUATOR_PUBLIC=true`;
`make studio` lists it, because that UI is the operator's own. Unlisted is not private:
`"public": false` is neuro-san's "protected" class, hidden from the Concierge list but
callable over the server's web API by anyone who can reach its port, and the same holds for
the optimiser. Both spend real budget, so never expose the server's port to a network you do
not control: `compose.yaml` publishes none, and anything else should bind to loopback or sit
behind a firewall. Both
agents' own models come from neuro-san's `llm_config` fallbacks, in
neuro-san-studio's order, so either runs on whichever provider has a key.

## What verification means here

The scheduling path was run against a real neuro-san server, not reasoned about.
With `ESP_OPTIMIZER_CRON="*/1 * * * *"` to shorten the wait:

```text
Starting PeriodicEventInitiator with 1.000000 seconds period
Found 1 periodic agent interactions
HealthProbeServer started on port 8081

{"message": "Received a optimizer.StreamingChat request for '
Scheduled optimisation wake. Run one wake, and report only if a better
topology was found. Most wakes find nothing; say nothing when that happens.
'", "user_id": "system", "Timestamp": "2026-08-22T13:14:01.233063", ...}
```

`user_id: system` with no client attached is the property that matters: the
framework initiated that interaction by itself.

**What is not verified:** a wake completing a full evaluation *through the
server*. Both of this project's 500-per-day models were exhausted when the
above was captured, so the front agent's own reasoning call returned 429 before
it could call `RunWake`. The wake path itself is verified separately and
repeatedly by `apps/optimizer/run_optimizer.py`, which runs the identical
`esp.service.optimizer.wake()`; what the server adds on top of it is the
trigger, and the trigger is what the transcript above shows.

That distinction is worth stating rather than glossing: an exhausted quota
stopping an agent before it reasons is an environment limit, and reporting it as
a verified end-to-end run would be exactly the kind of overstatement the rest of
this repository is built to avoid.

## Security

No key is committed here and none ever will be. Everything reads from the
environment; see [SECURITY.md](SECURITY.md). `.gitignore` covers the cache, the
generated networks and the state directory.
