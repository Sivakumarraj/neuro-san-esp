# Follow-up on tied predictions

**Random choice among tied predictions did not show a reliable advantage.** We froze the [protocol](TIE_PROTOCOL.md) at commit 1820eca before generating outcomes. The paired experiment used seeds 801–824 and excluded every job from the previous study. Each arm had four initial networks and twelve additional evaluations per seed. The starting trees deliberately excluded the density worker. This stress test is separate from the original comparison.

| Rule | Correct out of 1,152 | Wins / ties / losses against first | Search calls | Final calls |
| --- | ---: | --- | ---: | ---: |
| First among predicted ties | 1,014 | 0 / 24 / 0 | 34,344 | 4,656 |
| Uniform among predicted ties | 1,019 | 6 / 16 / 2 | 33,216 | 4,512 |
| Random unseen tree | 1,029 | 10 / 11 / 3 | 39,024 | 6,000 |

The initial leader solved 839 cases. Each search improved on it in every seed, both on search and final data. Random tie-breaking minus first was +0.43 percentage points with a paired bootstrap interval from −0.43 to +1.39. Random search minus first was +1.30 points with an interval from −0.09 to +2.86. Seed-level resampling used the same method as the original experiment. Do not interpret these small differences as proof of improvement.

## Why the per-decision comparison differs

The first policy had 205 non-abstained ties across 288 decisions. On those fixed panels, uniform selection among the leaders averaged 0.56 points below choosing the first on separate audit tasks. It beat the incumbent in expectation 29.80% of the time, against 33.17% for the first. This audit cost 133,792 additional worker invocations. These panels are correlated. Changing earlier decisions can change the trajectory, so per-panel results and full-run effects need not agree.

The first four seeds also contain a complete enumeration of all 326 feasible trees on search cases only. This ceiling uses more evaluations and cannot be ranked alongside the search arms on equal terms.

From a fresh source copy, run `python -m esp.ties`. It regenerates [summary.json](../../experiments/ties/summary.json) and all seed records in experiments/ties. The expected data digest is `a50180e425f6121314c4bf6954e376cd1eec6e2d7810acaca02bdfc1ccec802e`. The published values are deterministic task results, not measurements of LLM agents. The next controlled comparison should limit worker invocations equally in a different task family.
