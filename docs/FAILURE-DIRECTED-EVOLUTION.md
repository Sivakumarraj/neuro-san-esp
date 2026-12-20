# Failure-directed evolution under a fixed budget

Can execution failures tell us which intervention to try next? On the archived
Meridian runs, failure counts helped select output checks. Turning on every
applicable check did even better. There is no demonstrated advantage for
failure-guided topology selection in the available archive.

## Reproduce

Use the repository's Python 3.12 development environment. The commands read
committed results and generate a local report. They make zero provider calls.

```sh
make diagnose
make repair
make counterfactual
make repair-benchmark
make repair-report
python -m pytest tests/test_autopsy.py tests/test_penalty_tool.py tests/test_repair*.py -q
```

The benchmark writes results/repair/summary.json. The report includes the
selected routes, every proposal and decision, supporting documents by record ID,
the original and revised numbers, and search paths for each fold and seed.
The output is ignored by Git as a generated experiment. To vary the budgets, run
the following command with a separate output path.

```sh
python scripts/repair_experiment.py benchmark --budget 1 --token-cap 720000 \
    --seeds 20 --out results/repair/ablation.json
```

## Experiment 1. Repair archived agent replies

Each policy sees the same frozen replies from its base network. The cost of
generating those replies is shared across policies. There is no inference after
the network replies. The local document pass and verification have CPU costs.
The proposal budget controls search effort separately from inference.

The baseline is the archived network response. Each mutation enables one
deterministic verification route for the network output. The three routes
cover differences between two penalties, sums for two incidents and depot
totals. Selection starts empty. On the 200 Judge replies per network, rank
remaining routes by how many wrong answers they cover. Evaluate at most two
routes, one at a time. Keep a route only when it fixes at least one training
answer and breaks none. The control samples without replacement under the
same rule and budget for seeds 0 through 19. The always-on baseline uses all
three routes without search and is unconstrained by proposal count.

Freeze the policy before loading the 80 Fresh replies (40 questions twice).
Fresh has been examined in prior work and motivated this experiment. Treat
it as retrospective replay. Neither the repeats nor the 20 random orderings
are independent new test questions.

| Network | Original | Random mean | Guided | Always on |
| --- | ---: | ---: | ---: | ---: |
| Designer | 60/80 | 67.60/80 | 72/80 | 76/80 |
| 2cc4 | 72/80 | 74.55/80 | 76/80 | 79/80 |

Both guided policies selected differences and depot totals. There were no
two-incident sums in the training errors, so the guided policies missed a useful
route. Neither introduced a wrong answer on Fresh. The always-on verifier
corrected every multi-incident penalty answer, with one other error left for
2cc4 and four for Designer. The two designs used different models. Compare
policies within each row.

| Archived inputs | Judge tokens | Fresh tokens |
| --- | ---: | ---: |
| Designer | 1,030,623 | 461,857 |
| 2cc4 | 650,027 | 267,369 |

The repository's accounting correction applies to older logs. Historical
list prices in the JSON are estimates. Absolute monetary error is summed over
parseable integer replies only. Compare the numeric pair counts before comparing
errors. These are synthetic contract units.

## Evidence boundary

The policy receives a question, the ungraded reply and an indexed snapshot of
Meridian document text. The evaluator alone has task answers, task IDs and
historical grades. The verifier has no access to World objects or answer keys.
Its full-document index gives it more evidence than top-k retrieval. Using the
same index in the always-on control separates that privilege from selection.

J004 originally returned 500 twice on Designer. The records yield 12 times
4,375 and 37 times 3,875. The absolute difference is 90,875. F11 changes from
3,125 to 161,250. The archived 2cc4 replies already got both examples right.

PenaltyTool implements the Neuro SAN sync and async CodedTool interfaces.
The host supplies a Ledger as penalty_ledger in sly_data. The default policy
calls it deterministically after the model replies. It does not change HOCON,
existing genome hashes, original logs or the production serving path.

```python
from esp.eval.penalty_tool import Ledger, ROUTES
from esp.repair.policy import Policy

# docs maps filenames to text. Use an independently trusted inventory.
ledger = Ledger.from_documents(docs, manifest=expected_names)
decision = Policy(ROUTES).apply(question, original_reply, ledger)
```

An unsupported template leaves the reply unchanged and unverified. Insufficient
evidence on an enabled route returns review with no amount. A malformed ledger
raises EvidenceError at ingestion. The benchmark generates complete snapshots
from seeded worlds. A caller passing the keys of a partial retrieval result as
its own manifest cannot detect missing records. The parser supports exactly
three Meridian templates and integer rates, with no real contractual exceptions.
Human review is required before any business action.

The standalone verifier matched all 62 supported questions across synthetic
world seeds 8759, 8760 and 8761. Tests also perturb hours, rates, document
order and missing or conflicting evidence. This tests the verifier in isolation.

## Experiment 2. Selection from an archive of 12 measured genomes

Each search reserves 240,000 historical tokens per entire network evaluation.
The 960,000-token ceiling allows four candidates including the starting Designer.
A measurement above its reservation stops the study. The algorithm charges
the full 17-task evaluation even for hidden or unusable rows. It cannot see
candidate token counts while selecting. Actual costs below the cap can differ.

Split task positions modulo five into folds. Each arm starts with the same
Designer and random first probe. Later probes use either random order or
distance-weighted interpolation over observed training grades using ESP
structural features scaled by their ranges. The failure arm gives twice the
weight to tasks currently missed by its parent. The uniform arm gives every
task equal weight. Require a strict training improvement without any newly
wrong training answers. Test grades never select a candidate. Each seed
contributes one held-out prediction per eligible task across the five folds.

| Cohort | Starting score | Failure | Uniform | Random |
| --- | ---: | ---: | ---: | ---: |
| Complete cases | 13/13 | 260/260 | 260/260 | 260/260 |
| Designer answered | 14/16 | 266/320 | 266/320 | 274/320 |

The complete-case study removes T03, T06, T07 and T08 because at least one
network had a provider failure. The starting genome is perfect on the remaining
tasks. This is a ceiling check. The follow-up sensitivity analysis removes only
T08, on which Designer failed to return an answer. An unavailable candidate
answer counts as unsuccessful. The chosen networks had 14, 14 and 6 held-out
outages respectively. This exploratory analysis was added after seeing the
ceiling, and outages explain the difference. Repeating seeds does not increase
the number of distinct tasks. This archive search selects existing genomes.
It cannot evaluate newly generated topologies or establish live savings.

## Next decisive experiment

Freeze an unseen corpus and a set of permitted mutations before collecting
new responses. Compare failure-directed, uniform and random proposals under
identical models, tool access, retrieval width and hard inference limits.
Keep the deterministic verifier as a control. Record failed calls as well as
successful ones. Report training gains, held-out losses, latency and cost per
verified answer. No live runs or deployment are part of this offline change.
