# Decision-aware recovery under limited computational budgets

This is a separate synthetic test of a small approval tree. Two workers must concur and the third is advisory. Hidden retry outputs and correct decisions enter the evaluator only. The policy sees current votes, uncertainty, prior probabilities for replacement votes and the final target, costs and remaining budget. These probabilities are hand-set scenarios, not learned estimates.

For an intervention set, multiply the two approval probabilities under conditional independence. If the resulting probability is p and the estimated probability of a positive target is q, predicted accuracy is pq + (1−p)(1−q). Compare the change from no action per unit of cost. The single-action baseline compares one repair with no action. The pair-aware rule can also choose two simultaneous actions. The oracle alone sees outcomes.

|Policy|Correct / 8|Cost units|Harmful changes|
|---|---:|---:|---:|
|No intervention|2|0|0|
|Random feasible single|2|7|0|
|First feasible retry|3|7|2|
|Highest uncertainty|2|7|1|
|Largest estimated absolute impact|3|7|2|
|Single-action expected gain|4|4|1|
|Pair-aware expected gain|5|6|1|
|Exhaustive oracle|6|5|0|

In the joint case, neither individual repair can flip both negative votes. With a budget of two, the pair can. A misleading prior also caused one harmful pair-aware decision. The eight constructed scenarios are behavioral checks, not a representative sample. They omit realistic correlation, estimated provider costs and learned recovery probabilities. [Prior work](RELATED_WORK.md) includes related decision policies. No novelty claim is made.

Run `python -m esp.decision_recovery` to regenerate [the records](../../experiments/recovery.json).
