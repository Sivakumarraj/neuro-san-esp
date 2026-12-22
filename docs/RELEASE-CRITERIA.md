# ESP v1 candidate acceptance record

This is a local candidate. The package keeps its existing version. Nothing
in this record authorizes paid execution, deployment, a tag or publication.

See the [merged local checks](LOCAL-VERIFICATION.md) for test counts,
coverage, baseline results and outstanding validation.

## Frozen scope

| Gate | Evidence required | Implementation |
| --- | --- | --- |
| Reconciliation | Preserve local runner and integrate upstream workflow | Backup commit 7f6c501 and merge 68e02e7 |
| Historical integrity | All 114 original replies retained, reviewed and traceable | [Review](ANSWER-AUDIT.md) and [ledger](answer-audit.json) |
| Evaluation | Reject ambiguous benchmark replies, lock incompatible caches | Whole-answer protocol and regression tests |
| Prediction | Preserve observed zero and record fallback choices | Predictor regression and per-round decisions |
| Controls | Three searches and two fixed references on identical splits | [Pilot](THREE-WAY.md) |
| Recovery | Persist before attempting work, check digests, stop on failure | Per-seed journals and explicit resume |
| Access | No credentials for replay, no automatic paid execution | Local CLI, no optimizer in inspection mode |
| Reproduction | Fresh installation, tests, Studio, local demo | See commands below |
| Public readiness | Resolve security advisories and verify target environments | Open until independently checked |
| Research evidence | Real held-out results with predeclared seeds and budgets | Live study pending approval |

A release requires no unresolved correctness, data loss, unexpected spending,
security or documented workflow blockers. Improvements unrelated to those
gates belong in the next cycle. A negative research result is publishable.
A simulation is never a real-provider comparison.

## Reviewer path

Use Python 3.12 in the repository root. The project uses editable installation
and checkout assets. Commands below use PowerShell and require no provider key.
Package installation needs package access.

```powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -e ".[dev]" pyhocon
$env:ESP_NO_DOTENV = "1"
& $py -m scripts.esp_cli doctor
& $py -m scripts.esp_cli demo
```

Open <http://127.0.0.1:8787> and stop with Ctrl+C. The recorded demo shows
the original 40 matched pairs. It uses no provider and accepts no keys.
The 114-answer review covers the larger archive, including later recoveries.

```powershell
& $py -m scripts.esp_cli studio
```

Open <http://127.0.0.1:4173> for graph inspection. Stop with Ctrl+C.
The inspection launcher uses temporary registries and omits provider keys.
Do not use the historical Studio networks to reproduce the pilot. They
demonstrate earlier model and presentation settings.

```powershell
& $py -m scripts.esp_cli audit
& $py -m scripts.esp_cli benchmark
& $py -m scripts.esp_cli benchmark --simulate --seed 42
& $py -m scripts.esp_cli resume --simulate --seed 42
& $py -m scripts.esp_cli report
& $py -m pytest tests -q --cov --cov-fail-under=85
```

Audit prints the reviewed ledger on a public checkout. Full regrading
requires the private source archive. Report inspects the default live seed
without launching it. Simulation reports use a different directory.
Use [the experiment protocol](THREE-WAY.md) for other limits and seeds.
The optimize and benchmark commands invoke the same controlled pilot.

## Research boundary

[Three simulated seeds](pilot-simulation.json) produced 750 synthetic
responses with zero model calls. Guidance chose a nonfirst proposal in 8
of 12 rounds. Both evolutionary methods chose the same winners throughout.
Rescaling the penalties left the chosen winners unchanged in these trials.
Fit and selection use S01 through S10. J001 through J020 are held out until
the winners are fixed. Those questions recur across seeds.

| Strategy | Mean simulated accuracy | Mean simulated fitness |
| --- | --- | --- |
| Independent random | 81.7% | 0.7783 |
| Unguided evolution | 80.0% | 0.7641 |
| Guided evolution | 80.0% | 0.7641 |
| Designer | 75.0% | 0.7076 |
| Solo | 60.0% | 0.5767 |

The pilot matches evaluation counts. Token costs and request counts can
differ. Stop thresholds are checked between requests. Upstream retries and
partial failures may be unmetered. Future analyses must distinguish resource
limits from equal candidate counts. Do not pool recovered trials with the
new answer-only protocol or infer general superiority from these numbers.

## Security and release boundaries

Keep .env, runs, credentials, raw replies and local diagnostics private.
The checked-in site is a read-only replay. The optional online worker accepts
one interactive provider key, isolates its process and redacts the key.
Do not expose the local server or Studio to the Internet. Model responses
and downloaded results may contain confidential data.

The paid GitHub experiment is a separate OpenAI workflow. It can resume
across multiple jobs. It must remain disabled during offline work.
Keep the dependency audit blocking. The original orjson 3.12.0 lock
triggered PYSEC-2026-4403 through PYSEC-2026-4406. The updated runtime
uses meteorjson through both parent SDKs. See the
[dependency record](../SECURITY.md#dependencies-and-known-advisories).
The new lock changes the experiment fingerprint. Preserve old checkpoints
and repeat simulations in a fresh directory or checkout. Never edit a
manifest to force resumption across this boundary.

Before publishing, rerun clean Linux and Windows CI, Docker and provider
integration checks, verify the final Studio manifest and obtain the owner's
approval for public artifacts. Additional providers, new domains, a learned
Prescriptor, and hosted live optimization are outside this candidate.
