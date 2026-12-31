# Local verification

Runs were performed on Windows, CPython 3.12.13. Results below overlap and must not be added.
The original test environment uses existing installed dependencies. It is not a clean installation of the lock.

## Test record

| Command or check | Outcome |
| --- | --- |
| Original d1cb334 archive, python -m pytest tests -q | 1,321 passed, 9 skipped, 2 failed. Missing .git broke tracked file counts and git check-ignore. |
| Both failures in a checkout | Both passed without changing the original tests. |
| Checkout, python -m pytest tests -vv --tb=short | 1,326 passed and 9 skipped in 1,017.62 s. This run collected the first three new tests before later changes. |
| Offline modules, docs, package, distribution and Git regressions | 39 passed, 1 skipped. |
| python -m pytest tests/test_local_model.py tests/test_web.py tests/test_three_way.py -q | 122 passed after the strict-grade change. |
| python -m ruff check esp tests apps scripts research | Passed. Both changed JavaScript files passed node --check. |
| Chrome via Playwright | 1350 × 900 and 390 × 844. Inspected choices, exported JSON, edited tree, injected timeout, retried and ran new search. |
| Hardware and transport | Local Windows x86-64. No external model calls. Independent smoke test with installed Neuro-SAN 0.7.5. |

The nine skips cover the absent private Gemini archive, POSIX file locking, six GNU Make cases
and Linux devcontainer behavior. Browser screenshots are in docs/screenshots/esp09.
The browser check covers the new reviewer. The older BYOK web page was syntax and API tested only.

## Research and review

The historical script wrote an identical decision-traces.jsonl to the untracked local research copy.
The original three-way simulation was rerun for each seed, then compared on all 36 decisions.
A separate model-assisted reviewer replayed the paired experiment. The reviewer identified ignored
simulation inputs, unchecked summaries, hard-coded round counts and a test that included the incumbent.
The submitted fixes include the original reports and regression cases for altered summaries and seed 605.

The independent enumeration in research/check_evidence.py agreed with all 1,248 solver targets.
Run the [reproduction commands](research/REPRODUCTION_GUIDE.md) to check the digest and comparisons.
A fresh environment loaded the allocation lab from the wheel installed with --no-deps.
The experiment returned the same digest without the SDK. This proves only the standard-library workflow.

## Build, security and limitations

The sdist and wheel built locally. The full Windows installation failed building the pinned Pillow source
without MSVC. The existing development environment uses Pillow 13.0.0 and differs from the lock.
Do not treat the local test environment as a patched deployment.
The pip-audit check covered 121 PyPI pins with no findings reported.
It omitted the separately pinned Pillow source and did not verify the entire installed environment.
See [security notes](../SECURITY.md) before using model or deployment features.

The initial local verification used no external security testing or paid services.
The local server restricts Host and Origin, binds loopback, limits request size, validates inputs,
bounds work and verifies seed files. It is for a single trusted user. Digest checks protect against
accidental drift. They do not authenticate arbitrary third-party data.

## Separate follow-up

The two policy tests in tests/test_esp09_ties.py passed before the 24-seed study.
Its protocol was committed at 1820eca. The expected digest starts with a50180e425f6.
The 12-seed study remains unchanged. Do not pool the experiments.

## Main integration and equal-cost scheduling

The [offline workflow](https://github.com/Sivakumarraj/neuro-san-esp/actions/runs/52897774351)
passed on fd44f02. Both hosted dependency audits on that commit passed with the pinned Pillow
version assertion enabled. See [full CI](https://github.com/Sivakumarraj/neuro-san-esp/actions/runs/52897774335).
An extracted ZIP reproduced all three data digests. Independent enumeration verified 2,496
scheduling targets. The two primary arms agreed on all 1,152 final rewards.

The subsequent reviewer checks passed on Windows with 13 focused tests, Chrome at both viewport
sizes, JavaScript syntax and Python lint. The browser test includes cost accounting, policy
switching, saved history after reload and a second export. Before the changes the history endpoint
returned 404, the diagnostics tab was absent and mixing output folders overwrote a summary.
Scheduling records retain their original source hash. The output guard changes the module hash
for new runs. Compare the data digest, protocol and summary when replaying to a fresh folder.

The Windows fresh runtime lock and Linux container checks passed on fd44f02. They do not
change the native build prerequisites on the author's machine. The updated wheel reproduced
the scheduling digest from an empty environment outside the source checkout using --no-deps.
The transfer refit matched the full saved JSON with scikit-learn 1.9.1. A separate check
re-executed the training and evaluation workers and recomputed the primary interval.
The focused research, reviewer, documentation and distribution selection passed 35 tests
with one platform skip. These counts overlap the other runs.

Six importer and HTTP tests passed. The importer compared all 326 valid allocation exports,
rejected edited and oversized input and recovered a PowerShell file with a byte-order mark.
The Neuro-SAN 0.7.5 validator accepted exported trees 01300 and 11111.
For test counts and coverage on subsequent commits see the
[main workflow](https://github.com/Sivakumarraj/neuro-san-esp/actions/workflows/ci.yml?query=branch%3Amain).

The Windows launcher ran with Python 3.14.11 while another service occupied 8765. It bound a
different port on 127.0.0.1 and printed the actual address. The health response and summary
matched the expected digest and 50 missed guided rounds. A separate binding test checks
that the CLI respects a fixed port when fallback is disabled.
