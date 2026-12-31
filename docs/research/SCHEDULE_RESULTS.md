# Does predictive screening help under equal worker budgets?

**Guided and random search solved 1,018 of 1,152 final cases each.** The
[protocol](SCHEDULE_PROTOCOL.md) at 9dc920d preceded the code and all outcomes.
All four policies measured 16 four-worker trees per seed. Every arm used 36,864 search
visits and 4,608 final visits over seeds 901–924. The common initial leader solved 1,010
cases. All figures describe deterministic interval scheduling. A worker visit is one greedy
schedule construction. It does not capture predictor overhead or model latency.

| Policy | Exact optima | Wins / ties / losses vs random | Difference in percentage points (95% paired bootstrap) |
| --- | ---: | --- | --- |
| Random unseen tree | 1,018 | 0 / 24 / 0 | Reference |
| Unguided | 1,019 | 1 / 23 / 0 | +0.09 [0.00, +0.26] |
| Guided | 1,018 | 0 / 24 / 0 | 0.00 [0.00, 0.00] |
| Guided with diverse panels | 1,017 | 1 / 21 / 2 | −0.09 [−0.43, +0.17] |

## Why the primary interval collapsed

The two arms kept the shared initial leader on 18 of 24 seeds. On two more they agreed
after leaving it. On the four remaining seeds the finalists were structurally different but
returned identical rewards on every final instance. Different schedules can have the same
reward. Resampling 24 zero differences can only return zero. This does not prove equivalence
on new distributions. The single additional success for unguided search is exploratory.

## Inspecting rejected proposals and withheld chains

| Audit measure | Guided | Diverse |
| --- | ---: | ---: |
| Rounds with a better rejection | 143/288 | 143/288 |
| Also better than the leader | 97/288 | 104/288 |
| Abstentions using the first proposal | 1 | 5 |
| Choice minus uniform panel expectation | +0.29 pp | +0.38 pp |

The held-out topology test used ten chain structures per seed. Predictions from the 16
guided search measurements missed their independent audit accuracy by 7.77 percentage
points on average. A constant training mean missed by 7.48. The 240 observations share
cases within seeds. No independent-sample significance claim follows.

The two panel audits used 516,096 visits. Chains added 30,720. These 546,816 visits were
charged separately after finalists were fixed. Full diagnostics cost more than all four
searches combined. There is no evidence of net savings. The task, seeds and tree sizes
differ from the [earlier tie study](TIE_RESULTS.md), so this comparison cannot isolate the
effect of cost on the earlier results.

[Raw summary](../../experiments/schedule/summary.json) · [Independent check](../../research/check_schedule.py) ·
[Replay instructions](REPRODUCTION_GUIDE.md)
