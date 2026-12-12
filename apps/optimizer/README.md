# The Optimiser

The optimizer periodically selects and evaluates candidate agent networks.
Each evaluation can consume provider quota. Capacity depends on the route,
number of tasks and network size. Use `--no-optimizer` when generating a
Studio manifest for inspection. Never enable a schedule merely to view graphs.

The CLI and the Neuro-SAN coded tool let the wake acquire its lease before
reading mutable state. Windows uses a byte-range lock and POSIX uses flock.
Keep shared state on a local disk with one service owner. The
[serving guide](../../SERVING.md) covers setup, budgets and recovery.

The [latest offline verification](../../docs/proofs/2026-12-13.md) ranked
200 candidates using historical measurements. The token predictor failed its
shuffled-target check and was excluded. No live optimizer was scheduled.

## What one wake looks like

```text
1.  take the lease            one optimiser at a time, or two wakes spend the
                              same budget twice and write over each other
2.  read yesterday's state    the population, and which models are spent today
3.  prime the failover ladder so this fresh process does not rediscover this
                              morning's exhaustion by paying for it again
4.  Phase C, free             mutate 400 candidates, rank them with the
                              Predictor, zero provider calls
5.  evaluate up to 3          the best unseen ones -- saving state after EVERY
                              candidate, not at the end
6.  quota hit?                stop. That is a normal ending, not an error, and
                              the population is untouched
7.  release the lease         in a finally block. And it expires anyway, in
                              case this process never reaches the finally block
```

Steps 1–3 and 7 are all about being interrupted, because interruption is the
expected ending rather than a failure.

## The two agents

| Agent | What it does |
| --- | --- |
| `Optimizer` | The front man. `invocation: "event"`, so neuro-san fires it with no user and no request. Calls `RunWake`, then decides whether the result is worth mentioning. |
| `RunWake` | A `CodedTool`. Runs the wake and returns a finished measurement as JSON. **Ignores its arguments**, so the model cannot direct it. |
| `ReportFinding` | Drafts three sentences for an engineer who has not looked at this in a week. It cannot send them anywhere. |

## The rules it runs by

**The model decides nothing that costs money.** Which candidate to evaluate is
chosen by the surrogate and the mutation operators, in code, from measured
fitness. The model's job is to notice that something improved and write it up.

**Silence is the correct outcome.** Most wakes find no improvement.
The agent is instructed to say nothing when `improved` is false. A service that announces every wake
trains its operator to ignore it, and then the one wake that matters is ignored
too.

**It cannot do anything irreversible or outward-facing.** There is no tool that
deletes and no tool that sends. This is a process that wakes hourly with a
language model in it and no human in the loop; the surface it can reach is the
whole safety argument, and the surface is two read-and-measure tools.

**Exhaustion is remembered per day, not permanently.** A model retired for good
would leave the service dead after its first bad afternoon. Keyed by UTC day, it
recovers by itself at the quota reset — and UTC because the service may move
host, and a local-time boundary would double-spend or skip a day when it does.

**A quota failure is never recorded as a score.** A daily cap does not fail
every task at once; it starts failing them part-way through a candidate, which
produces a plausible-looking partial score. Cached, that tells the search
forever that a good network is mediocre.

## Run it

Check the configuration before spending anything:

```bash
python apps/optimizer/run_optimizer.py --check
```

A wake refuses to start if a fatal check fails. A misconfigured evaluator does
not crash — it scores every candidate zero and caches it — so refusing to start
is by far the cheaper failure.

One wake, by hand or from any scheduler:

```bash
export PYTHONPATH=$PWD AGENT_TOOL_PATH=$PWD
export ESP_STATE=$PWD/state
export OPENAI_API_KEY=...   # or ANTHROPIC_API_KEY / GOOGLE_API_KEY

python apps/optimizer/run_optimizer.py
```

```json
{
  "wake": 4,
  "generation": 2,
  "evaluated_this_wake": 3,
  "population": 11,
  "best_fitness": 0.8453,
  "improved": true,
  "stopped_because": "",
  "exhausted_today": [],
  "note": "a better topology was found",
  "selection": "3 chosen by the Predictor, trained on 11 measurements"
}

best so far: 6859dda0dfabcf2d  mut:reassign_model  acc=0.88 tokens=130,026 agents=5 fitness=+0.8453

MATERIAL: a better topology was found -- worth telling someone.
```

`selection` is how this wake's candidates were picked, and it is there because
the alternative was invisible. Below the Predictor's eight-sample threshold every
prediction is the same constant, so the ranking is a no-op and the wake is
spending real budget on an arbitrary slice. It says so in that case:

```text
"selection": "3 taken in the order they were bred -- the Predictor is untrained
              (5 of 8 measurements), so this is a random search"
```

A wake that spends its budget measuring seeds reports `selection` as empty,
because nothing was chosen.

As a service, on neuro-san's own schedule — see [SERVING.md](../../SERVING.md):

```bash
AGENT_MANIFEST_FILE=$PWD/registries/manifest.hocon \
python -m neuro_san.service.main_loop.server_main_loop
```

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | did something, **or correctly did nothing** |
| `1` | refused to start: a preflight check failed, such as no key for the configured model |

A declined lease exits `0`. A scheduler overlapping a wake that is still
evaluating is normal operation:

```text
skipped: another wake holds the lease (wake-1787401390,
taken 2026-08-22T12:23:10.884733+00:00); it expires in 57 min
```

The expiry time is in that message deliberately. Without it, an operator reading
"another wake holds the lease" cannot tell a busy service from a wedged one.

## Settings

| Variable | Default | What it does |
| --- | --- | --- |
| `ESP_STATE` | `state` | population, per-day spend, exhausted models, lease |
| `ESP_LEASE_SECONDS` | `3600` | how long a wake may hold the lease before it counts as dead |
| `ESP_OPTIMIZER_CRON` | `0 * * * *` | overrides the manifest schedule |
| `MAX_PER_WAKE` | `3` (in code) | real evaluations one wake will attempt |
| `SURROGATE_POOL` | `400` (in code) | candidates ranked per wake — free, so it runs even when only one can be afforded |

## Honest limits

**It has not yet beaten the baseline.** Three real evaluations exist. Beating a
baseline needs a population, a population needs budget, and budget arrives at
three candidates a day. If it never beats the baseline, that gets reported as
the result — `esp/report/build.py` renders a negative outcome as readily as a
positive one, and distinguishes "a search ran and lost" from "no search ran",
because those are different claims.

**The Predictor is currently worse than useless.** On three training samples its
cross-validated rank correlation is `+0.000` — no better than chance, printed as
such by `make offline`. The machinery is correct and the ranking costs nothing;
its *quality* is a function of how many real evaluations have accumulated, which
is exactly why this runs every hour instead of once.

**A full wake through the server is unverified.** The scheduling path is
verified — the server fires the interaction with `user_id: system` and no client
attached. What has not been observed is a wake completing a full evaluation
*inside* that server process, because the provider quota was exhausted when it
was tried. The wake itself is verified repeatedly through
`run_optimizer.py`, which runs the identical code.
