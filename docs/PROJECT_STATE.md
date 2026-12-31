# ESP-09 project state

The research branch was integrated into main at b25db51 on top of e109293. The starting checkout was d1cb334.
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
The [scheduling study](research/SCHEDULE_RESULTS.md) compares four search policies with identical
worker costs. It retained equal rewards on every guided and random final case.
The [size-transfer test](research/TRANSFER_RESULTS.md) compares six predictors on disjoint
network sizes and task batches. Lower score error did not ensure better selections.
The allocation reviewer now exposes cost and uncertainty diagnostics and local run history.
The owner authorized GitHub main integration. Paid calls, deployment and direct submission remain outside scope.
