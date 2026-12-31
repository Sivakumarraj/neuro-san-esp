# Predicting performance across tree sizes

This diagnostic asks whether the three-neighbor rule generalizes across network sizes.
Freeze before scoring. Do not tune, pool with search studies or change the allocation workers.
Use ESP allocation search batches of 24 fresh cases per seed. Check case disjointness.
In each split shuffle the ordered feasible keys once using the first seed, then partition
without replacement into six-tree panels, discarding leftovers.

| Split | Seeds | Agents | Depth | Trees |
| --- | --- | --- | --- | ---: |
| Training | 1001–1012 | 2–4 | 2–3 | 72 |
| Calibration | 1101–1110 | 5 | 2–3 | 60 |
| Evaluation | 1201–1211 | 6 | 4–6 | 66 |

Report training panel reward-vector diversity before evaluation. Use the existing structural
features plus average capacity, item weight and item value normalized by generator maxima.
Compare training mean, three-neighbor regression on the original structural distance,
ridge regression (alpha 1), random forest, extra trees and gradient boosting (64 estimators,
seed 17, otherwise library defaults). Fit only training labels. Clip predicted accuracy to
[0,1]. Round predictions to ten decimal places before ranking. First wins ties.

Use the population standard deviation across the six predictions for the candidate picked
by the neighbor rule as a disagreement indicator. Freeze the median calibration disagreement
as the maximum accepted value. No calibration outcome enters the threshold. Compare missed
better options with and without this gate, report coverage, and include all model rankings
as descriptive comparisons. The primary comparison is three-neighbor versus mean absolute
error. Resample paired evaluation panels 4,000 times using the original interval routine.
Report the number of distinct reward vectors and all measured worker calls. A panel is one
seed and one six-tree set, so topology and case effects cannot be separated. This assesses
prediction on a fixed set of options. It cannot demonstrate optimization savings.
