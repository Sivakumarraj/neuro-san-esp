# Changing the six-candidate panel

The baseline takes the first six viable mutations from the generated list. The intervention keeps the first and greedily maximizes minimum feature distance for five more, considering up to 24 proposals. The prediction rule is unchanged. The two policies have their own later histories, so divergence after the first different choice is part of the intervention.

Mean pairwise feature distance increased from 1.642 to 2.194. Guided and diverse tied for best predicted score in 77 and 70 rounds respectively. The mean advantage of the chosen proposal over uniform selection from its own panel was −0.11 and −0.73 percentage points. The latter comparison averages actual scores of all six, avoiding another random draw.

Mean absolute error decreased from 7.12 to 6.22 points while mean regret increased from 2.73 to 3.68. Diverse minus guided final accuracy was −0.17 points with a paired seed bootstrap interval of [−0.52, 0.00]. No demonstrated improvement. See [summary](../../experiments/allocation/summary.json).
