# Milestone record

| Work | Files | Verification |
| --- | --- | --- |
| Baseline and original pilot | docs/audit, research/historical.py and research/esp09 | All three seeds matched. The archived checkout had two Git-only test failures, resolved in a Git checkout. |
| Allocation study | esp/lab.py, esp/study.py, esp/review.py, experiments/allocation | 12 seeds, 1,248 distinct cases. Fresh replay gave the same digest. |
| Decision lab | esp/review_web.py, esp/review.html, esp/review.js, research/browser_check.py | Desktop and mobile tests passed. Summary tampering and three-round regression tests passed. |
| Independent review | research/reconcile.py, research/check_evidence.py and tests | Added frozen references, restricted panel maximum to proposals in the test and verified summaries. |
| Recovery | esp/decision_recovery.py, experiments/recovery.json | Eight policies by eight synthetic scenarios. Tests cover joint action, harm and exhausted budgets. |
| Model evidence | apps/web, tests/test_local_model.py, experiments/local-reader.json | FLAN-T5 through the SDK returned a name plus extra text. The strict grade is false. |
| Handoff | README, docs/research, screenshots and Start-ESP09.cmd | See VERIFICATION.md. |
| Tie-break follow-up | esp/ties.py, experiments/ties | 24 new seeds. Random tie-breaking gained five cases over first-choice selection. The paired interval includes zero. |
| Scheduling | esp/schedule.py, research/check_schedule.py, experiments/schedule | 24 new seeds, 2,496 distinct cases. Guided and random returned identical final rewards at matched cost. |
| Reviewer follow-up | esp/review modules, esp/schedule.py, research/browser_check.py | Retained local run history, cost frontier and selective risk. Regression tests reject mixed study folders. |
| Size and depth transfer | research/transfer.py, research/check_transfer.py, experiments/transfer.json | Six predictors across 198 distinct trees. The gate accepted all eleven evaluation panels. |
| Allocation HOCON restoration | esp/review.py, tests/test_esp09_import.py | All 326 exports round-tripped. Neuro-SAN validated the first guided choice and the hand design. |
| Windows launch | Start-ESP09.cmd and esp/review_web.py | With port 8765 already occupied, the fallback server returned the original benchmark summary. |

Hosted Windows installation passed at fd44f02. Local native prerequisites remain missing.
