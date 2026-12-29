# Can a predictor identify the better network before execution?

**Guided and random search returned the same final network on all twelve seeds.** Both solved 526 of 576 final allocation cases. In the guided search, 50 of 96 proposal pools contained an alternative better than the choice on independent audit cases. On 33 occasions it also beat the previous leader. A round-level miss is not evidence that the entire search would have improved.

## Two experiments answer different questions

1. The historical simulator reproduced 49/60 for random and 48/60 for both evolutionary methods on seeds 42–44. It planted a feature-dependent response distribution and reused 20 judge questions. The replay matched the original script on 36 proposal lists and selections. The guided policy excluded accuracy from ranking in eight rounds and tokens in none. A separate 200-candidate archived ranking excluded tokens. Mixing those accounts would misstate how the guided search worked.
2. The allocation study runs a new deterministic policy on actual ESP trees. The surrogate predicts accuracy from three measured neighbors. Each prescription edits one link, including enabling or removing a worker. Execution, followed by exact grading, determines whether to retain the proposal. Invocations measure work separately. This small mechanism test cannot establish a language-model effect.

## Trace one choice

Seed 601, guided round 1, changes 01330 into 01300. The predictor averaged three neighbors to predict 95.83%. Five proposals tied. Generation order selected 01300. That tree and the incumbent 01003 each solved 25 of the 32 audit cases. Rejected 11330, 01331 and 01335 each solved 26. The official winner still came from the initial set. Open [the trace](../../experiments/allocation/601.json) or inspect Decisions in the local app.

## How reliable was ranking?

The mean within-panel absolute prediction error was 7.12 percentage points, versus 5.80 for the training-mean predictor. Mean panel RMSE was 7.87 points. Among 68 panels with defined ranks, mean Spearman was −0.038 and Kendall tau-b was −0.039. A best observed option appeared in the first two predicted positions in 71.88% of panels, allowing ties in observed score.

The mean gap to the best panel member was 2.73 points. Among the 480 rejected slots, 119 beat the selection. Nearest-neighbor standard deviation was zero on 32 missed decisions. Neither the novelty distance threshold of 1.5 nor the spread threshold of 0.15 led to abstention. Coverage was 100%, with 52.08% of accepted decisions missing a better panel member. The ten-bin absolute calibration gap was 4.46 points across proposal slots. This describes accuracy predictions, not calibrated probabilities for a safe decision.

## Consequences

The fixed six-worker design scored 529/576. Its 3,456 final worker invocations exceeded guided search's 3,120, while its design required no automated search. The guided audit added 112,288 worker invocations on top of 23,472 search calls. No measured savings or general search advantage follows from these data. The next test should vary the tie-break rule on new tasks with less dominant initial networks, keeping proposal pools fixed for the ranking analysis.

[Protocol](EXPERIMENT_PROTOCOL.md) · [Baselines](BASELINE_COMPARISON.md) · [Diversity](ABLATION_STUDIES.md) · [Limits](THREATS_TO_VALIDITY.md) · [Reproduction](REPRODUCTION_GUIDE.md) · [Research sources](RELATED_WORK.md)
