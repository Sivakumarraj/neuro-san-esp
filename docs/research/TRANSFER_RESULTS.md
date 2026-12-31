# Can a predictor generalize from small networks?

Three-neighbor regression reduced mean absolute error by 2.27 percentage points relative to
the training mean. The paired 95% bootstrap interval for the reduction was 0.99 to 3.37.
Yet it still missed a higher-scoring alternative on four of eleven evaluation panels.
The spread across six models stayed below the calibration threshold on every decision.
The gate achieved 100% coverage and 36.36% selective risk. It flagged none of those four
errors. This diagnostic offers no evidence of avoided evaluations.

## Frozen size and depth split

The [protocol](TRANSFER_PROTOCOL.md) was committed at e70bb8a before implementation at
0141832. Training used 72 shallow networks of two to four workers. Calibration used 60
unlabeled five-worker networks. Evaluation used 66 six-worker networks with depth four or
higher. All 198 network keys and 792 cases were unique across panels. There were 6,240
training visits and 9,504 evaluation visits. Calibration needed case features only.
The median calibration disagreement was 4.81 percentage points. The maximum observed
evaluation disagreement was 4.60 points.

| Predictor | MAE (pp) | Mean panel RMSE (pp) | Misses / 11 | Mean regret (pp) | Mean defined Spearman |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training mean | 8.68 | 8.98 | 5 | 2.27 | Undefined |
| Three neighbors | 6.42 | 7.42 | 4 | 1.52 | 0.162 |
| Ridge | 5.56 | 6.69 | 4 | 1.52 | 0.384 |
| Random forest | 4.56 | 5.05 | 5 | 2.27 | 0.336 |
| Extra trees | 4.98 | 5.63 | 6 | 2.65 | 0.045 |
| Gradient boosting | 4.46 | 5.24 | 5 | 2.27 | 0.013 |

Only the neighbor-versus-mean error contrast was primary. Ten panels had defined rank
correlations for the nonconstant models. The constant predictor chooses the first tree
after the seeded shuffle. A miss means a strict improvement was available. Regret measures
the best observed accuracy minus the selected accuracy. Lower average error did not imply
fewer missed choices. Gradient boosting is a particularly clear example.

Six structurally distinct networks produced two to six different reward vectors in training
and one to five in evaluation. In one evaluation panel all outputs matched. Each panel uses
a different task batch. Larger networks, greater depth and fresh cases change together.
This is a fixed-panel prediction exercise on rule-based allocation. It does not establish
cross-provider transfer or improved evolutionary search.

[All predictions and outcomes](../../experiments/transfer.json) · [Independent arithmetic and outcome checks](../../research/check_transfer.py) · [Reproduction](REPRODUCTION_GUIDE.md)
