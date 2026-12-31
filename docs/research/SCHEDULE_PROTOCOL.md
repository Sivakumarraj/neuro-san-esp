# Equal-cost search on weighted interval scheduling

Freeze this protocol before generating any outcome for seeds 901–924. Development tests use
separate seeds. The primary contrast is guided minus random final exact accuracy. Use the existing
4,000 paired seed bootstrap resamples and 95% percentile limits. Other contrasts are exploratory.
Keep all seeds, including ties. No tuning on final or audit data.

Each case contains ten half-open intervals with integer start in 0–19, duration 1–8 and reward
1–29, drawn independently and uniformly with Python Random. Use seed × 1,000 plus offsets
0–23 for search, 100–131 for audit and 200–247 for final scoring. Reject duplicate cases.
Compute the optimum by finish-time dynamic programming. Verify independently by enumeration.

Use the existing five parent digits with exactly four active agents. For scheduling, assign the six
role positions reward, earliest finish, reward per time, shortest duration, latest start and input
order. Each worker greedily adds compatible jobs. The root delegates from scratch, descendants
inherit one more accepted interval where possible. Return the highest feasible reward in the tree.
Withhold every four-level chain from search for an out-of-family prediction diagnostic.

Each arm starts with the same four random eligible trees and measures twelve more without
replacement. Each measurement costs 24 × 4 worker visits. Charge actual visits, with no cache
discount. Use the earliest measured leader on ties. Random samples uniformly. Evolution forms a
six-member panel nearest to its leader by changed digits, shuffling before stable sorting. The
unguided arm takes the first. Guided uses the existing three-neighbor predictor and takes the
first predicted maximum, falling back to the first proposal if distance exceeds 1.5 or spread
exceeds 0.15. A second guided arm selects six by max-min feature distance from the closest
twelve, starting with the closest. Use the same round seed across arms.

Lock all finalists before any audit or final scores. Score the guided panels on independent audit
cases, counting a strict improvement over the choice and separately over both choice and leader.
Report the mean score of a uniform draw on those panels as a comparator. Predict all withheld
chains from the final guided history before auditing them. Compare mean absolute error with a
constant search-mean prediction. Report the search, diagnostic and final worker costs separately.
Also score the shared initial leader. These deterministic workers do not model API cost or latency.
