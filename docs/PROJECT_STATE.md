# ESP-09 project state

The local research branch is research/esp09-submission. The starting checkout was d1cb334.
The study code is e0da181. The data and reviewer were added at ffa9da4.
Review fixes, controlled recovery and independent replay checks are in 4053ccf.
Local model grading was corrected at 368d9f4. The original checkouts are unchanged.

## What a reviewer can verify

The [study](research/ESP09_REPORT.md) includes the two analyses and references the raw data.
For the new allocation experiment, changing a tree changes delegation, inherited orders and answers.
The search trains on its previous observations only. Independent audits run after selection.
A local server reads versioned files. A separate subfolder holds new interactive runs.
The existing paid provider paths remain separate.

The main negative finding is a lack of improvement over the initial shared networks.
Both guided and random search solved 526 of 576 final cases with identical finalists.
Scores from a local language model, an SDK echo, a simulation and the rule-based study remain separate.

The [follow-up](research/TIE_RESULTS.md) used four deliberately weaker initial trees and 24 new
seeds. All three search methods improved on the initial leader. The paired difference between
random and first tie-breaking was inconclusive. The evidence and policy are separate from the
12-seed benchmark shown in the playground.

Start with [verification](VERIFICATION.md) and [next actions](NEXT_ACTIONS.md).
No live inference study, paid call, push, external submission or deployment was made.
