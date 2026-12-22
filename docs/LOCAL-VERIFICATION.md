# Local verification after upstream repair integration

The candidate combines the local security changes in c56303b and upstream
44731fe in merge 462cd3d. GitHub has not been updated by this work.
The [release checklist](RELEASE-CRITERIA.md) defines the scope.

## Verification record

The base suite contained 1,189 tests in 85 files. The merge added 21 tests
and removed none. The follow-up ran all four new test files plus packaging,
documentation, report, container and three-way tests. All 82 passed on each
platform. The 61 repeated tests count only once. Coverage includes both sets
of measurements. These were incremental checks across the merge.

| Environment | Unique passing tests | Skipped | Combined ESP coverage |
| --- | --- | --- | --- |
| Windows Python 3.12.13 | 1,209 | 1 POSIX | 90.03% |
| WSL Python 3.12.16 | 1,210 | 0 | 89.78% |
| WSL Python 3.13.18 | 1,210 | 0 | 89.78% |

The six initially skipped Linux tests passed separately with Node 24.19.0,
the cached FLAN-T5 Small weights and local Gemini records. Their follow-up
coverage is excluded. Windows coverage combined six disjoint groups and the
affected tests. All 85 preserved artifacts matched the pre-work hashes.
The extra PDF files in the original checkout remain untracked.

The Python audit reproduced four orjson advisories on the old lock and
none on the replacement. Both SDK pins now use meteorjson. The dev PDF
reader and the container installer were upgraded separately. See
[dependency details](../SECURITY.md#dependencies-and-known-advisories).
These are local Python package checks. No hosted scan, system package
audit or review of a deployed service is implied.

## Evidence and limitations

- The historical ledger has 114 unique decisions, including 46 originally
  rejected replies with correct openings. Original credit was 53 and the
  unblinded retrospective review credited 99. Both networks scored 34/40
  on the fresh subset. The legacy review and future answer-only tests
  are separate protocols.
- The [merged simulation](pilot-reconciled.json) uses seeds 42, 43 and 44.
  Independent random search scored 49/60, both evolutionary approaches
  48/60, Designer 45/60 and solo 36/60 on repeated synthetic observations.
  Guided and unguided selected identical winners on every seed. The
  750 synthetic responses incurred zero provider calls. The
  [original report](pilot-simulation.json) retains its original fingerprint.
- The [repair experiment](FAILURE-DIRECTED-EVOLUTION.md) used a different
  historical archive. Run the command below with a new output path.
  Across 20 seeds at a 960,000-token reservation, failure-directed,
  uniform and random each scored 260/260 on 13 complete tasks.
  Four tasks were excluded. On the Designer-answered subset the scores
  were 266/320, 266/320 and 274/320 respectively. Repeated tasks are
  not independent observations. All 62 counterfactual checks passed.
  On 80 archived 2cc4 replies, directed checks improved 72 to 76,
  while applying all checks scored 79.
- Studio inspection used loopback only with the optimizer omitted.
  Replay is a recorded demonstration. Live inference, real provider usage,
  cost-matched superiority and hosted operations remain unverified.

## Reproduction

Use a fresh checkout to avoid mixing old protocol fingerprints. Follow the
[offline setup](RELEASE-CRITERIA.md) and [simulation protocol](THREE-WAY.md).
Choose a new path for analysis output to retain all earlier reports.

~~~powershell
& $py -m pytest tests -q -ra --cov --cov-report=term --cov-fail-under=85
& $py scripts/repair_experiment.py benchmark --out runs/new-repair.json
~~~

Real Gemini tests require a separate decision about provider access, quotas
and data handling. Check current pricing and project limits before running.
A three-seed pilot has up to 900 distinct successful network responses.
A network response can require several API calls. Stop thresholds apply
between responses and cannot guarantee a hard billing limit. No live results
or publication approval are recorded here.
