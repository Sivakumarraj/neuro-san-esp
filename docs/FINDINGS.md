# Findings

The long-form record: what the measurements said, what running the
system changed about them, and the prior art this sits next to. The README
keeps the summary; this keeps the argument.

**Correction, 10 October 2026: every token and dollar figure was twice the real one.**
neuro-san's front man reports a run's usage as the network's total and again per model, and
the runner added both. The figures below are counted once, from the same committed logs:
`esp/eval/accounting.py` halves a record written before the fix as it is read, and no stored
measurement was rewritten. Accuracy, every ratio between networks, every p-value and every
fitness value are unchanged, because the token scale of the fitness was halved with them.
Plans and estimates made at the time are quoted as they were made.

## What was measured

**Twelve networks, 17 tasks each, 204 real task runs on real model calls.** Three seeds
and nine mutants, every one of them cached with its per-task outcomes and its genome in
`tests/fixtures/cache/`, summarised in `results/history.json`.

| Origin | Accuracy | Of what it answered | Never finished | Tokens | Agents | Fitness |
| --- | --- | --- | --- | --- | --- | --- |
| **`mut:reassign_model`** | **0.9412** | **0.94 (16/17)** | **0** | 179,800 | 5 | **0.8941** |
| `mut:reassign_model` | 0.8824 | 1.00 (15/15) | 2 | **130,026** | 5 | 0.8453 |
| `mut:split_agent` | 0.8824 | 0.94 (15/16) | 1 | 136,034 | 5 | 0.8441 |
| `mut:merge_agents` | 0.8824 | 0.94 (15/16) | 1 | 190,889 | 3 | 0.8376 |
| `mut:toggle_search` | 0.8824 | 0.94 (15/16) | 1 | 172,613 | 5 | 0.8368 |
| `mut:split_agent` | 0.8824 | 0.94 (15/16) | 1 | 197,194 | 5 | 0.8319 |
| `mut:add_agent` | 0.8235 | 0.93 (14/15) | 2 | 124,831 | 2 | 0.7941 |
| `mut:merge_agents` | 0.8235 | 0.93 (14/15) | 2 | **121,335** | 3 | 0.7926 |
| `seed:flat_pair` | 0.8235 | 0.88 (14/16) | 1 | 158,037 | 3 | 0.7852 |
| `seed:solo` (one agent, one tool) | 0.8235 | 1.00 (14/14) | 3 | 188,858 | 1 | 0.7835 |
| `seed:designer_shaped` (the designer's shape) | 0.8235 | 0.88 (14/16) | 1 | 192,640 | 4 | 0.7761 |
| `mut:rewire` | 0.7647 | 0.87 (13/15) | 2 | 236,725 | 3 | 0.7107 |

**The search beat all three seeds twice, and both wins came from the same knob.** The best
network answers 16 of 17 against `designer_shaped`'s 14, on 7% fewer tokens. A second one
reaches 15 of 17 for 33% fewer. Six networks now sit on the Pareto front; five of the six
are evolved, and the one seed on it is there only for being the smallest.

**Both winners reassigned the front man's model and left every specialist alone.** The best
puts `gemini-3.5-flash` on the Coordinator and keeps all four specialists on
`gemini-3.1-flash-lite`; the cheaper winner does the same with `gemini-3.5-flash-lite`. The
agent that decides *who to ask* is the one worth paying for, and the agents that do the
looking are not. That is a per-agent setting neuro-san already supports, that nothing in
the framework tunes, and that is invisible in the topology — two networks with an identical
shape and a different model assignment are a 5.9-point accuracy difference apart here.

**The best network is the first to finish all seventeen tasks.** Every other measured
topology lost at least one run to a timeout or a blown recursion cap. Its single miss is a
wrong answer to T07 — it said `Bright Circuit` — which is a different and more respectable
failure than not finishing. A better router does not merely choose better; it stops the
network wandering until the clock runs out.

**The cost spread across the population is 95%**, from 121,335 tokens to 236,725, for
accuracies inside 18 points of each other. Topology and per-agent model assignment changed
what answering cost by a factor of two, and that is precisely the measurement neuro-san
cannot make today. It is only visible because of the `TOKEN_SCALE` fix below —
under the saturated scale everything clipped to the same penalty and scored as
indistinguishable.

**The Predictor did not contribute to this result.** `results/history.json` records one
cross-validated quality report, at generation 1 on nine samples: **spearman −0.333, mae
0.049, `beats_random: false`**. That is the surrogate the search actually ranked with, and
it ranked worse than chance.

Refitting `report_quality` over all twelve committed measurements says something better,
with a caveat attached. Across three input orderings and forty cross-validation seeds — 120
runs — spearman came out **positive every time, +0.261 to +0.725, median +0.618**, beating
the 0.2 threshold in all 120. At eleven measurements the same sweep gave +0.219 to +0.636,
median +0.509: the estimate is improving as samples accumulate, which is the expected shape
and not yet a result. `make figures` reruns both sweeps from committed data; the figures are
after the model-tier fix [below](#a-defect-in-the-model-tier-feature-measured-and-fixed).

The spread is still part of the finding. At this sample size the number moves by almost 0.5
depending on how `KFold` happens to split, so **any single figure quoted from it is an
artefact of a seed** — which is why a range is given here and nowhere is one value.

**The twelfth network is the first the Predictor actually chose.** A service wake trained on
eleven real samples, ranked a pool of mutants, paid for the top of it, and the candidate it
picked beat everything measured before. That is the ESP loop working end to end, once. On
its own it is not evidence that the surrogate beats picking at random. The offline selection
test [below](#does-the-predictor-pick-better-than-chance) is: trained on nine networks, it
picks the best of three unseen ones 62% of the time against 33% for chance. A search with the
Predictor and one without it, on the same budget, has still not been run. So the
improvement is credited to the evolutionary search, with the Predictor's contribution
measured offline only.

`esp/surrogate/predictor.py` reports `spearman` as `None` rather than `0.000` when there
are too few samples to cross-validate, because a placeholder printed in a measurement's
format is worse than an absence.

### The accuracy tie among the seeds is not a finding

All three seeds score 0.8235, and this table used to read *"identical accuracy — topology
did not change what these networks could answer"*, over a row of three 0.82s and the words
*"zero errors"*. They each failed three of the seventeen tasks, for different reasons:

- `solo` hit neuro-san's **recursion cap** on all three (T06, T07, T08) and never produced
  an answer to any of them. Its accuracy on those questions is unknown, not zero.
- `designer_shaped` **timed out** on one at `max_execution_seconds=600` and got two
  genuinely wrong.
- `flat_pair` timed out on one and got two genuinely wrong.

neuro-san returns a timeout and a blown recursion cap as ordinary answer strings, so they
reached the scorer, compared false against the expected answer, and were cached as wrong
answers. The runner already refused to cache an evaluation poisoned by a provider quota —
with a comment warning about *"a plausible-looking partial score that gets cached
forever"* — but the guard did not cover the two failures that actually happened.

Split the two apart and the ordering among the seeds inverts: on the questions each
actually finished, `solo` got everything right and `designer_shaped` did not. What topology
changed there was **how often the network finished at all**.

`tests/test_task_outcomes.py` pins this, including on the committed fixtures, so it cannot
quietly stop being true.

### Where the unfinished runs are

Seventeen of the 204 task runs never finished, all of them among the first eleven networks. They are not spread evenly:

| Task | Shape | Networks that never finished it |
| --- | --- | --- |
| T08 | 3-hop full-corpus aggregation | 9 of 12 |
| T06 | 3-hop full-corpus aggregation | 6 of 12 |
| T03 | 2-hop | 1 of 12 |
| T07 | 3-hop | 1 of 12 |

T06 and T08 are full-corpus aggregations — *"across all forty contracts, which has the
highest…"* — and `CorpusSearch` returns three documents a query, so answering one means
about fourteen successive searches. Three of the twelve managed T08. They are not free to
fail: whatever a network spends looping on a question it cannot answer is charged to it as
cost, so the spread above measures efficiency *and* failure mode together. Separating them
needs a re-measurement this project has not been able to buy.

The winner's two unfinished runs are worth naming precisely, because one of them is not
its fault: T08 was the 600-second timeout every network hits, and T03 came back as a
provider `500 INTERNAL`. It answered correctly everything it finished.

All twelve were measured on the same base model, **`gemini-3.1-flash-lite`**. That is not
incidental — the model is part of the genome hash, so a fitness compared across models
would not mean anything, and the table above is only a comparison because one model
produced all of it. `reassign_model` changes a *per-agent* model override inside that
network, which is why the winner is still comparable with the rest.

**The search that ran is one generation deep, and the free tier is why.** A candidate
costs about 165 provider requests across the task set, and the tier caps requests *per
day, per model* — 500 a day here, so one day's allowance buys three candidates. Eleven
candidates is roughly four days of budget spent in the right order: three seeds, then six
mutants bred from them, then a second generation of two. `results/history.json` records
one generation-1 quality report and no generation 2, because the budget ran out rather
than the search converging. A deeper search is a budget problem, not a code problem.

The free half did work as advertised: **118 candidates were scored by the surrogate** on
the way to those eleven real evaluations, at no provider cost. That ratio is the entire
argument for ESP over plain evolution, and it holds here even though the Predictor's
ranking did not.

`esp/eval/failover.py` moves to another model when a daily budget runs out, retiring the
spent one and rewriting in-flight calls. The measured caps live in `DAILY_CAPS` there, not
here, so there is one place to correct when a provider changes its mind.

**The ladder itself was wrong, and a run proved it.** It held three 20/day models, and a
candidate needs about 165 requests — so failing over to one of them spends 20 requests,
changes what is being measured mid-evaluation, and fails anyway. On 22 August a run
walked all four rungs in under three minutes with nothing measured. The rule was stated
correctly in a comment (*"the full ones allow 20/day, which buys no candidates at all"*)
directly above a list that broke it, which is why the caps are now **data** and the
ladder is derived from them:

```python
LADDER = [m for m in _PREFERENCE if DAILY_CAPS[m] >= REQUESTS_PER_CANDIDATE]
```

A prose rule cannot be checked against a list that contradicts it. An executable one can,
and a test now does.

The report states the budget ceiling on its first page rather than presenting one
generation as a converged search. Those are different claims, and the weaker one is the
true one.

## Held-out tasks: what this task set can and cannot support

Every result above selects a network on the same seventeen questions it
measures it with. That is the weakest point in the whole argument, and it can be
tested without spending anything, because each evaluation recorded the outcome
of every individual task. Split the seventeen in two, rank the population on one
half, and see where that half's winner lands on the other. Two hundred random
splits, nine tasks selecting and eight judging (`make holdout`).

It gives two answers, and they point in opposite directions.

**No, half of seventeen tasks cannot identify which network is best.**

| | |
| --- | --- |
| Selection winner also ranked first on the held-out half | 0% of splits |
| Selection winner ranked in the held-out top three | 0% of splits |
| Its mean held-out rank | 7.2 of 12 |
| Population ordering carried across the split, accuracy alone | +0.022 |
| Population ordering carried across the split, full fitness | +0.108 |

A rank correlation of +0.022 is no relationship at all. The reason is arithmetic
rather than mysterious: accuracy over eight tasks takes nine possible values and
moves in steps of 0.125, while the entire cost penalty across this population
spans about 0.03 — less than a quarter of one step. So held-out accuracy sorts
the networks into three or four large ties, and the cost terms decide the order
inside them. Which networks land in which tie is split-specific.

**This is a limitation of the measurement, not of the networks, and it
invalidates one kind of claim made above.** "This network is the best of the
twelve" does not survive a held-out split. Anything resting on the ordering of
individual networks — which operator is best, whether +0.8941 genuinely beats
+0.8453 — is inside the noise of a seventeen-task set. The fix is more tasks,
and nothing cheaper works: a better estimator cannot recover a signal the
sample size does not contain.

**The bred population beats the designer's shape out of sample. That choosing within it
worked is not shown.**

| | |
| --- | --- |
| Searched winner beat the designer's shape on held-out tasks | 90% of splits |
| A network drawn at random from the other eleven beat it | 85.5% (mean over splits) |
| Mean held-out fitness margin over it | +0.0224 |
| The designer's shape, mean held-out rank | 10.4 of 12 |
| Mean held-out rank, the nine evolved networks | 5.8 of 12 |
| Mean held-out rank, the three seeds | 8.5 of 12 |
| Best evolved beat best seed, each chosen on the selection half | 66% of splits |

The winner is chosen on the selection half and judged on tasks that took no part in
choosing it. Evolved networks outrank hand-written ones by two and a half places on
average.

**The 90% had no baseline, and it needs one.** The designer's shape is eleventh of twelve on
all seventeen questions, so almost any network in this population beats it on almost any
half: one drawn at random does so 85.5% of the time, against the chosen winner's 90%.
The figure supports the population, not the choosing. Two further things keep it from
being a clean held-out test: the token term is measured on all seventeen questions, so
it is the same on both halves, and the parents that bred the population were chosen on all
seventeen. On all seventeen, the best network and the designer's shape differ on two
questions (T06 and T08, both whole-corpus aggregates), an exact McNemar p of 0.5. The 200
splits share seventeen questions between them, so 90% is a description of these networks,
not a probability. `make holdout` now prints the baseline beside the rate.

**A correction.** This table used to end with "best evolved network beat the
best seed on held-out tasks: 100% of splits". No command printed it, and it was
not a held-out result: it picked each group's best by its score on the held-out
half itself, and it set the best of nine evolved networks against the best of
three seeds, which favours the larger group before any network is compared.
Choosing each group's best on the selection half and judging it on the other,
as every other row here does, gives 66%. `make holdout` now prints both, the
in-sample one labelled as such, so the old figure cannot be quoted as a
held-out result again.

So the claim this evidence supports is the population-level one, **on these seventeen
questions the population the search bred beats the shape the designer produces**, and not
the per-network one. The held-out bank below did not reproduce even that for the one
evolved network it measured. The headline table
is still the honest report of what was measured; what it cannot bear is being
read as a ranking.

Two caveats on the test itself. Held-out questions come from the same generated
world, so this measures stability across questions rather than transfer to a new
domain, which would be a stronger test and needs a second world. And the
selection half is itself only nine tasks, so the winner it picks is noisier than
a real search's would be after a fuller run.

## The held-out bank: the first out-of-sample measurement

Every figure above selects and judges networks on the same seventeen questions, or on
halves of them. `esp/eval/bank.py` generates 250 more over the same corpus, about
entities the seventeen never name, with every answer re-derived from the corpus text by a
test. The first live run on it, on 25 September 2026 with a free Gemini key, measured two
networks on the first 24 questions, four at each depth. `make bank-report` reproduces this
table from `results/heldout_bank/`, with no key.

| | Held out (24) | Tokens | On the 17 | Tokens |
| --- | --- | --- | --- | --- |
| `seed:designer_shaped` | **23 / 24** | 79,543 | 14 / 17 | 192,640 |
| `mut:reassign_model` 6859dd | 21 / 24 | 88,370 | 15 / 17 | 130,026 |

**The evolved network did not beat the designer's shape on questions it was not selected
on.** It answered two fewer and spent 11% more tokens, reversing the 33% saving it showed
on the seventeen. The whole difference sits in one shape, the four-document penalty
arithmetic, where it got 1 of 4 and the designer 3 of 4; at every other depth, including
the nine-document sums, both answered 4 of 4. Paired question by question, two questions
separate them and both favour the designer, an exact McNemar p of 0.5: **no difference is
established in either direction**. What the run settles is narrower, and it matters for
the headline: out of sample, it gives no support to the evolved network being better.

**The bank is easier than the seventeen for these networks.** The designer scored 96% here
against 82% on the seventeen, whose two whole-corpus aggregates (T07 and T08) nearly every
network fails, and the bank asks nothing like them. A bank that separates networks needs
harder shapes, such as aggregates over all forty contracts that a three-document retrieval
cannot answer in one call. That is the next change, and it is not made here.

**Why only two networks and 24 questions.** The free tier allows 500 requests a day on each
flash-lite model and a question costs about ten. The champion, `3bf9c0`, could not be
measured at all: its router runs on gemini-3.5-flash, which the free tier allows about 20
requests a day, and which answered 503 "high demand" to three of four smoke-test questions
the same day. Network `6859dd` was chosen because it is evolved, ranked second, and runs
only on the 500-a-day models.

### The harder select set, calibrated

The bank could not rank networks because the designer's shape scored 96% on it. The select
set was built harder on purpose, and its first live measurement, on 26 September 2026 with a
free Gemini key, confirms it: on its first 20 questions, which cover every kind it asks, the
designer's shape answered **16 of 20 (80%)**, using 97,414 tokens. That is under the 90%
ceiling the experiment checks before it spends anything, so the set leaves room to tell
networks apart. All four misses are the same kind of question: late-delivery penalties
combined across incidents, hours times rate, summed or differenced. That is the shape the
evolved network also missed on the bank; arithmetic over several documents, not retrieval,
is where these networks fail. The report is in `results/calibration/`.

### The same-budget experiment, built and not yet run

Twelve networks and seventeen questions cannot say whether the Predictor helps, and the
bank above cannot rank networks. `make experiment` is built to answer both, and has not been
run: it needs a paid key. It searches twice from the same start with the same budget, once
choosing candidates by the Predictor and once at random; selects on 60 harder questions, 40%
whole-corpus aggregates; and judges each winner and the designer's shape on 100 questions
about entities the select set never names. At the default budget it measures about 89
networks, so each arm's Predictor trains on up to 49 rather than 12. Its logic is tested end
to end against a fake provider (`tests/test_experiment.py`); its answer is not known yet, and
this section will report it whichever way it falls.

### The token price hid the router

The fitness counts tokens. Every committed measurement also records what the provider charged
for it, and in dollars the ranking tells a different story (`make cost-report`):

| Network | Accuracy | Tokens vs designer | Dollars vs designer |
| --- | --- | --- | --- |
| `mut:reassign_model`, best measured | 0.9412 | −7% | +63% |
| `mut:reassign_model`, the champion | 0.8824 | −33% | −9% |
| `mut:split_agent` | 0.8824 | −29% | −22% |

The best network is cheaper in tokens and much dearer in money, because its router runs
gemini-3.5-flash while the designer's shape runs everything on gemini-3.1-flash-lite: 0.504
dollars a million tokens against 0.288. The champion, chosen as the cheapest win by tokens,
is not the cheapest network at its accuracy in dollars; `mut:split_agent` is. On the 24 bank
questions the champion also cost 31% more than the designer's shape. So the v1 fitness is
left as it was, because every committed result was selected under it, and the pool benchmark
selects on `esp.eval.pricing.fitness_dollars` instead.

### Two hundred judge questions, four new kinds

A paired test on seventeen questions needs a gap of more than 30 accuracy points to reach
p < 0.05 at all. With a third of the questions discordant, a hundred questions need an
observed gap of 12 points and two hundred need 9; to find a real gap four times in five,
about 16 and 11 points. `meridian-judge-200` adds a hundred questions to the judge set,
from the same half of the company, of four kinds none of the other sets asks: counts and sums
over a time window, totals over only the records that pass a condition, differences between
two records, and questions the documents cannot answer (a contract that does not exist, a
field no document records). Every one of them carries the same instruction to answer "not
stated" when the documents do not say, so the instruction gives nothing away, and a network
that invents an answer is wrong. No answer covers more than a quarter of the set, but a constant reply is not worthless:
always saying "not stated" scores 25 of the hundred and always saying "2" scores 24, about
14% of the judge-200 at best. That is this set's chance level, and a comparison should be
read against it rather than against zero. The corpus is unchanged, so every v1 measurement
stands. `tests/test_judge_plus.py` re-derives every answer from the document text.

### The pool benchmark, and two things its rehearsal found

One search per method is one sample of that method. The pool benchmark (`esp/evolve/pool.py`,
`make pool`) measures a pool of 120 networks once and compares strategies over it in hundreds
of replicate searches for free. It has not been run on a real provider. Building it against a
simulated provider found two things worth recording before anyone pays for it.

- **Scoring a pick on the answers it was chosen by rewards luck.** On a pool of pure noise, a
  per-question Predictor looked significantly better than random choice: its preference was
  consistent, the pool is fixed, and it happened to prefer the network that was lucky on
  those questions. A search now sees half the select questions and what it picks is scored on
  the other half. On one pool of pure noise the Predictor's advantage then disappeared, and
  a planted relationship was still found. That was not enough: the interval was still over
  the replicates of one pool, and a strategy with a fixed preference fooled it on most noise
  pools. Each comparison is now tested against a permutation null
  (see [the audit](#an-audit-before-the-paid-run)).
- **A tree-based Predictor cannot extrapolate.** Where larger teams do better and the
  measured start contained no team as large as the best in the pool, the Predictor could not
  guess it and did no better than chance. It ranks inside the range it has seen, which is
  why the paid run measures a broad pool rather than a handful.

The full-size rehearsal (`make pool REHEARSE=1`) made exactly the 9,000 question-runs the plan
prices, 7,200 for the pool and 1,800 for judging, for nothing. Its comparisons are of a
simulated world with a planted relationship, so they say nothing about real networks;
`results/rehearsal/` keeps them, labelled as simulated. Against the permutation null
([the audit](#an-audit-before-the-paid-run)) it calls two of nine strategy-and-budget
comparisons better than random, the network-level Predictor at 40 paid networks and the
per-question one with an upper-confidence bonus at 20, where the interval it replaced called
five. The relationship is planted, so all five were real; the three no longer called are the
power the honest test gives up. With the null it takes about half an hour on four cores.

### A Predictor that learns per question

`esp/surrogate/per_question.py` predicts, for a network and a question, the chance of a right
answer, from the network's structure beside the question's kind, so twelve networks on
seventeen questions are 204 training rows rather than 12. On a planted population where more
agents help totals and hurt joins, it ranks unseen networks on totals alone at a rank
correlation above 0.6, where even a perfect estimate of each network's overall average does
worse, because the average cannot say which network is good at which kind. It is tested for
learning more from more networks, narrower uncertainty with more data, and determinism
(`tests/test_per_question.py`). On real measurements it has not been tested yet; the pool
benchmark is where it will be.

## What the Predictor is, exactly

Asked directly in review — twice, and the second time by a co-author of the ESP paper, who
said he had *"a hard time understanding what the predictor surrogate is in the ESP for this
general use-case"* and described what it ought to be:

> Typically, the surrogate model is one or more ML models that act as predictors for various
> outcome objectives we expect from the target we are optimizing — in this case, the
> Neuro-san agent network. The prescription then generates actions optimized against the
> surrogate.

The first version was not that, and the confusion was the code's fault rather than the
reader's. It trained **one** model directly on the already-scalarised fitness. That single
choice fused the three things a reader has to be able to separate — what is predicted, how
it is scored, what proposes the next candidate — into one object, and no amount of prose
around it would have made them distinct.

### The three things, separated

| | What it is | Learned? | Where |
| --- | --- | --- | --- |
| **Predictor** | One `GradientBoostingRegressor` per outcome objective — 200 trees, depth 3, learning rate 0.05, subsample 0.9 — fitted on `(genome → outcome)`. Predicts **accuracy** and **token cost**. | Yes, from real evaluations | `esp/surrogate/outcomes.py` |
| **Fitness** | `accuracy − 0.06·min(tokens/300000, 1) − 0.02·(agents/9)`. A fixed weighting. Applied to *measured* outcomes it scores Phases A and D; applied to *predicted* outcomes it ranks Phase C. | No — arithmetic | `esp/evolve/loop.py::scalarise` |
| **Prescription** | Seven mutation operators plus elite selection, run against the Predictor. | No | `esp/genome/mutations.py` |

**Agent count is an objective with no model.** It is an exact property of a genome, so
`predict_outcomes` counts it. Asking a regressor to estimate a number already in hand adds
error and buys nothing. Depth is excluded from fitness entirely and is reported only.

Two things follow from making the split, beyond matching the paper. The weights stop being
baked into a fitted model, so re-weighting no longer needs a retrain on a population that
cost four days of provider budget to collect. And each objective becomes separately
measurable — which is how the next section exists at all.

### Splitting it found a defect: token cost does not beat its own null

Reported per objective over the twelve measured networks:

| Objective | spearman | permutation null | margin over null | margin sign | excluded |
| --- | --- | --- | --- | --- | --- |
| accuracy | +0.626 [+0.268 … +0.723] | **−0.072** [−0.361 … +0.298] | **+0.733** [+0.397 … +1.008] | positive 20 / 20 | 0 / 20 |
| **token cost** | **−0.531** [−0.795 … −0.382] | **−0.168** [−0.423 … +0.025] | **−0.350** [−0.552 … −0.116] | **negative 20 / 20** | **20 / 20** |
| derived fitness | +0.601 [+0.431 … +0.683] | — | — | — | — |
| *(the old single model, same data)* | *+0.618* [+0.261 … +0.725] | *—* | *—* | *—* | *—* |

Medians over 20 cross-validation seeds, per-seed range in brackets; each null is itself the
median of 12 shuffles. The single-model row is the 120-run sweep above. All of it is after
the model-tier fix and regenerated by `make figures`.

Re-run at 40 shuffles per null, the medians move — accuracy's null to −0.127 and token
cost's to −0.157, margins to +0.741 and −0.374 — and **nothing that matters moves**: both
margin signs hold at 20 / 20 and both exclusion counts are identical. The spearman column is
unchanged to three decimals, as it must be, since the shuffle count cannot touch it.

**The last column is the load-bearing one.** A margin is a difference of two noisy
quantities, and the null is the noisier: one seed can place token cost's anywhere between
−0.42 and +0.03. No point estimate of it should be quoted. What replicates is the decision —
token cost loses to its own null under every seed and shuffle count tried, accuracy under
none. That is what the gate acts on, and it is why the gate is recomputed per generation
rather than written down as a constant.

**The null column was not in the first version of this table, and leaving it out overstated
the finding.** That version reported −0.608 (−0.531 after the tier fix) as though zero were the no-signal baseline.
Cross-validation on twelve samples can manufacture negative rank correlation on its own:
hold out a high value and the training mean drops, so the model predicts low and the error
correlates with the truth in the wrong direction. The baseline has to be measured, not
assumed.

`permutation_null()` measures it the only way that means anything — shuffle the targets so no
relationship can survive, run the **identical** cross-validation, take the median over twelve
shuffles.

Measuring it corrected the record in both directions:

- **Accuracy's margin clears the null under every seed** — +0.73 at 12 shuffles, +0.74 at
  40, never below +0.39. The accuracy finding is not at risk. Its *null*, however, is not the
  settled −0.03 this bullet first claimed: it is −0.07 at 12 shuffles and −0.13 at 40, and
  individual seeds reach +0.30 (not because of ties; see the correction below). The margin
  survives because it is large, not because the baseline is known precisely.
- **Token cost's null is about −0.17, so the real effect is −0.35, not −0.53.** A third
  smaller than the raw correlation. The finding survives — the margin is negative in every one of 20
  seeds at both shuffle counts, and the Predictor genuinely orders candidates by cost
  backwards — but the dramatic version of the number does not.

**The null on a tied objective, corrected.** This paragraph used to say that accuracy's
null is weak because accuracy takes **four distinct values across twelve networks**, so a
shuffle "frequently maps a value onto an identical one and leaves the ordering largely
intact". That reasoning is wrong. A shuffle does leave more values in place on a tied
vector, but the shuffled copy correlates with the original no more than it does on an
untied one: over 20,000 shuffles, Spearman between accuracy and its shuffle has mean +0.00
and spread 0.30, exactly as for token cost
(`test_a_shuffle_decorrelates_a_tied_objective_as_fully_as_an_untied_one`). What remains
true is what was measured: accuracy's null drifts from −0.07 to −0.13 with the shuffle
count and single seeds reach +0.30, for a reason twelve samples do not show, and the
margin survives because it is large, never below +0.39. Token cost is the objective the
finding is about.

**And the spread is wide even where the null is sound.** The median is stable; a single draw
is not. Individual shuffled token correlations spread widely at this sample size, and the
*null itself* ranges from −0.42 to +0.03 across cross-validation seeds. The
margin over the null is the right statistic. It is not a precise one, and no figure in this
table should be quoted to three decimal places as though it were.

**Note the last two rows.** The combined figure barely differs — +0.60 derived from the
per-objective models, +0.62 from the old single model. The
scalarised surrogate looked healthy, was healthy by its own measure, and was concealing
this, because the accuracy term is large enough to carry the total on its own. That is the
part worth generalising: a single scalarised quality number cannot express *which*
objective is broken, and a multi-objective search reporting one number will not notice when
half of it is noise.

It is now said out loud in three places rather than left in a table: `make offline` prints a
warning under the quality line, the service puts it in the wake report an unattended
operator reads, and `tests/test_outcome_surrogate.py::test_token_cost_is_anti_predicted_on_the_committed_population`
fails if it ever stops being true — so fixing it forces this section to be rewritten instead
of allowing it to go quietly stale.

**What has not been done:** nothing here diagnoses *why*, and no feature has been added to
try to fix it. Both need more than twelve evaluations to be worth doing, and inventing a
fix that cannot be validated would be worse than reporting the defect.

### Does the Predictor pick better than chance?

Every figure above describes the Predictor. The search uses it to **choose**: of the
candidates it could pay to measure, which one. `make ablation` asks that directly, with no
key and no calls. There are 220 ways to hold out three of the twelve measurements. For each
one it trains on the other nine exactly as a service wake does: cross-validate, gate, fit.
Then it picks the held-out network it predicts best and looks up how that network actually
scored.

| Picker | Picked the best of three | Mean regret (fitness) | Could rank |
| --- | --- | --- | --- |
| random (exact expectation) | 33.3% | 0.0387 | — |
| most agents, no training | 62.6% | 0.0106 | — |
| **Predictor, as a wake runs it** | **62.1%** | **0.0162** | 212 / 220 |
| Predictor, gate switched off | 71.8% | 0.0066 | 220 / 220 |
| Predictor, token cost always excluded | 62.3% | 0.0144 | 220 / 220 |

Regret is the fitness the pick left behind against the best network in its three. Where
the Predictor could not rank, because the gate excluded both objectives, its pick is scored
as chance.

**The Predictor picks better than chance.** It picks the best network nearly twice as often
as a random picker does, with well under half the regret. Of 20,000 simulated random
pickers on the same held-out sets, none did as well. That is a description, not a p-value:
the simulation treats the 220 sets as independent, and they are not, since each network is
in 55 of them, so the effective sample is nearer twelve than 220. It says nothing about
networks outside this population. It is still the first direct evidence in this repository
that the surrogate helps the search choose.

**Chance is not the only baseline, and a rule with no training does as well.** "Pick the
network with the most agents", with ties shared, picks the best of three 62.6% of the time
on the same 220 triples, against 62.1% for the Predictor as a wake runs it, and with less
regret (0.0106 against 0.0162); picking the
widest router or the strongest router model does about as well (64%). On these twelve the
larger teams are also the better ones, and a thirteen-feature Predictor trained on nine of
them can learn that much and not obviously more. Only the ungated Predictor, at 71.8%,
clears the rule. The ablation prints the rule's row now, and
`tests/test_ablation_baseline.py` pins it. The claim this supports is narrower than the one
above: the Predictor picks better than chance, and not yet better than the simplest prior.

**The gate makes the choice worse, and why is not understood.** The gate excluded token cost
in 205 of the 220 training sets, as the per-objective figures predict, and accuracy in 11.
Excluding token cost costs about ten points of "picked the best" and more than doubles
regret. The tokens-excluded row shows that exclusion alone accounts for nearly all of it.
Yet on these same held-out networks the token model is backwards. It puts a held-out pair
in the right order only 28.8% of the time (660 pairs), where chance is 50%, while the
accuracy model manages 84.8% (460 pairs). A term that ranks its own objective backwards is
improving the choice on fitness. Token spend and accuracy are uncorrelated across the twelve networks (Spearman
−0.08), so the obvious explanation, that spending tracks accuracy, does not hold. Twelve
networks cannot separate a mechanism from a coincidence.

**The gate stays on, and this is recorded against it.** The gate asks whether a model
predicts its own objective. On held-out networks the answer for token cost is no, as it is
in cross-validation. The ablation asks the question the search actually depends on, and on
that question the gate loses. Keeping a term because it helps for no known reason is how a
search comes to rest on an accident of twelve samples. Removing a safeguard on the same
evidence would be the same mistake the other way round. The gate is one argument to `fit`,
and `make ablation` will show when the evidence moves. The change this points to is gating
an objective on held-out *selection* rather than on its own rank correlation. Testing that
needs more measurements than exist.

**What this still does not show** is that a search using the Predictor finds better networks
than one that does not, for the same budget. Picking the best of three measured networks is
the step the search depends on, not the search itself. The online comparison needs paid runs
on both arms, and they have not been bought.

### The feature set

**The Predictor's input is thirteen numbers describing the network's structure and
configuration, and nothing that was measured:**

| | |
| --- | --- |
| Shape | `agents`, `depth`, `edges`, `mean_branching`, `max_branching`, `leaves`, `top_degree` |
| Tools | `searchers`, `searcher_fraction` |
| Models | `mean_model_tier`, `max_model_tier` |
| Prompts | `mean_instruction_chars`, `total_instruction_chars` |

The exclusion is deliberate and it is the reason the surrogate is worth anything: a feature
derived from a measurement would mean the Predictor needed a real evaluation in order to
predict a real evaluation. `_tier` maps a model name to its position on the cost ladder and
never raises on an unfamiliar one, because failover substitutes models that are not on the
list and a genome measured under a swapped model must not take feature extraction down
with it.

A gradient-boosted tree ensemble rather than anything larger because the training set is
**tens of samples**, and there is no neural network anywhere in this repository. Below eight
samples it refuses to fit at all: `predict` then returns the mean of whatever it has seen,
`ranks()` reports `False`, and both the batch loop and the service say out loud that the
generation is a random search rather than printing a ranking over one repeated constant. An
objective whose measured values are constant gets no model either, and a surrogate missing
one of its objectives does not claim to rank.

Quality is reported as **cross-validated Spearman rank correlation**, not error, because
the Predictor's job is ordering. It never has to price a topology correctly — it has to put
the promising ones above the hopeless ones so that real budget goes to the top of the list.
`report_quality` runs `KFold` over the whole scored population, publishes a figure per
objective **and** for the derived fitness, and names any objective that ranks no better than
chance rather than letting it disappear into a mean. It publishes whatever it says,
including the −0.333 above and the −0.608 in the section before this one.

**The deeper departure: there is no context.** ESP prescribes *actions for a context*, and
the Prescriptor is precisely the model that maps one to the other. This project has **no
context variable anywhere** — every candidate is evaluated against the same fixed seventeen
tasks. That is not an omission that could be patched by bolting on a network: with nothing to
map from, a Prescriptor has no input, which is why seven mutation operators occupy that slot
instead. Building a real Prescriptor here starts with deciding what the context *is* — a
task distribution, a budget, a domain — and that decision is the research, not the network.
Stated before a reader has to ask, because "ESP" without it invites exactly the confusion the
review raised. The per-question Predictor makes a workload of question kinds and a price cap
usable as a context, and `esp/evolve/context.py` is a tested seam for one; it ranks networks
someone else bred and learns nothing, so it is not a Prescriptor
([DESIGN.md](DESIGN.md#a-seam-for-context)).

**Where this is not canonical ESP.** In ESP as Cognizant AI Lab published it, the
Prescriptor is *also* a learned model — a network mapping context to actions, evolved
against the Predictor. Here there is no learned Prescriptor. The prescription step is the
seven mutation operators plus elite selection over measured fitness, so what this
implements is the surrogate-assisted half of ESP with an ordinary evolutionary search in
place of an evolved prescriptor. That is a deliberate simplification for a genome that is a
HOCON agent network rather than a fixed-length action vector, and it is a real difference
rather than a detail: anyone comparing this against the ESP papers should expect to find
one model here, not two.

### A defect in the model-tier feature, measured and fixed

Two of the thirteen features, `mean_model_tier` and `max_model_tier`, used to place each
agent's model by its position on the configured ladder, `gemini-3.5-flash-lite,
gemini-3.5-flash`, with anything off the ladder placed above everything on it. The workers in
every committed network run `gemini-3.1-flash-lite`, which is not on that ladder, so the
cheapest model was encoded as the *highest* tier. On a machine configured for Claude or
OpenAI every committed model fell off the ladder at once and the feature went constant.

The tier is now a property of the model: its rung (cheap or strong, from the model family),
then its release within the rung, so `gemini-3.1-flash-lite < gemini-3.5-flash-lite <
gemini-3.5-flash` and `claude-haiku < claude-sonnet` on any machine
(`esp/config.py::model_rank`). The 20-seed sweep at 12 shuffles, before and after:

| | token margin | token excluded | accuracy margin | accuracy excluded | derived fitness |
| --- | --- | --- | --- | --- | --- |
| before the fix | −0.472 [−0.661 … −0.238] | 20 / 20 | +0.628 [+0.367 … +0.989] | 0 / 20 | +0.643 |
| after the fix | −0.350 [−0.552 … −0.116] | 20 / 20 | +0.733 [+0.397 … +1.008] | 0 / 20 | +0.601 |

**No conclusion changes.** Token cost still loses to its own null under every seed and is
still excluded, and accuracy still clears its null under every seed. The token margin is
about a quarter smaller, the accuracy margin a little larger, and accuracy still carries the
combined figure.

Every Predictor figure in this document and the README is the after-fix one, and
`scripts/surrogate_figures.py` (`make figures`) regenerates all of them from committed data.
The one exception is the −0.333 in `results/history.json`: that is the Predictor the first
search actually ranked with, and it stays as recorded.

### The Pareto front now breeds

`pareto()` was computed on every run, written to `history.json`, and drawn in three PDFs.
Selection ignored it completely and took the top `elite` candidates by scalarised fitness.
That is multi-objective in the report and single-objective in the search, and the gap has a
cost: the cheapest network ever measured contributes nothing to breeding if one particular
weighting puts it mid-table — which is the exact outcome a Pareto front exists to prevent.

Parents are now chosen by non-dominated sorting on (accuracy up, tokens down, agents down),
topped up with the best scalarised fitness when the front is smaller than the elite, so a
one-point front cannot collapse the search onto a single parent. The batch loop and the
service wake share one `non_dominated()` so the front the reports draw and the front the
search breeds from cannot drift apart.

**That fix had a bug of its own, found on 10 October 2026.** A front larger than the elite
was cut in the order networks were measured. The seeds are measured first, so they stayed
parents whatever they scored, and a network found late could be left out however good it
was: with the twelve committed measurements loaded seeds first and the best network last,
the best was not a parent and the `solo` seed, 10th of 12 by fitness, was. The front is now
ranked by fitness before the cut, in the batch loop and the service alike, and
`tests/test_pareto_selection.py` measures the seeds first and the best network last.

## An audit before the paid run

Before any money goes through the pool benchmark, the whole repository was read again as a
reviewer would, and every command re-run from a clean install. Every committed number
reproduced. What the reading found is below, each with the test that now holds it; none of
it changes a committed measurement.

**The quota guard refused real answers.** It read "429" anywhere in a network's reply.
Incident INC-4429 is a document in the corpus, and three questions ask about it (T13, J004
and J017), so a network that named the incident while answering had its whole evaluation
refused as a quota failure, and nothing was cached. A resume would then pay for that network
again and stop at the same place: the paid run could not have finished judging. The loose
markers are now read only in errors and in replies that are agent failures. Every committed
T13 reply was the bare number 4, which is why no committed run met it.

**The scorer gave marks for listing numbers.** It checked that the reply contained the
answer. The judge set's answers are mostly small counts, and a reply of the numbers 0 to 20
contained the answer to 90 of its 200 questions, 115 with "not stated" added. Every
judge-plus question carries the words "not stated", so a reply that repeated the question
scored right on all 25 unanswerable ones. A measurement now uses `esp.eval.tasks.grade`: a
numeric answer is right only if it is the one number the reply states, apart from numbers
the question gives; sentences of the question are removed first; an abstention that states
a number has not abstained. The regression test re-grades the original 272 committed replies
and all 34 local reader trials from December. Each verdict must match its recorded value
(`tests/test_grade.py`).

**The pool benchmark's interval measured the luck of one pool.** It was a bootstrap over the
replicates of a single pool. The replicates vary, but which networks the pool holds, and
which of those were lucky on the scored questions, does not, so the interval tightened
around that luck as replicates were added. Tested with a strategy that ranks networks by a
hash of their own hash, which has a firm preference and no information: on 12 pools of pure
noise it came out better than random in 33% of strategy-and-budget comparisons and worse in
50%; on 12 pools where each network has its own ability, unrelated to its structure, 45%
and 44%.

Each difference is now tested against a permutation null: the same comparison on pools
whose measured outcomes are shuffled across networks, each network keeping its genome and
size, 19 permutations by default. The spread of the null is split into the part the
permutation contributes and the part the replicates do, and the p-values are Holm-adjusted
across every strategy and budget. On the same kinds of pool, the unadjusted 95% interval
excluded zero in 7.4% and 4.6% of comparisons against a nominal 5%, and the adjusted test
called 2 and 1 of 108 different; on small pools (40 networks, 20 questions), 5% and none.
Resampling the networks instead, a design tried first, stayed calibrated on large pools
and not on small ones (19% flagged), because a strategy with a fixed preference depends on
a handful of networks, which is the case the bootstrap is known to handle badly.

The test also shows how little one pool can establish. On pools where larger teams really
do answer more, a strategy that picked the largest team was ahead of random choice by
anywhere from −0.07 to +0.14 in fitness depending on the pool that was bred, and was called
better in 1 of 18 comparisons. An advantage has to be large, or the design has to change
(more scored questions, or more than one pool), before the benchmark can say it is real.
`tests/test_pool.py` holds the calibration and a planted advantage large enough to find.

**A network that could not be measured stopped the pool run for good.** The runner refuses
a network whose every question failed, as it should. The pool let that refusal escape, so a
run stopped at the network and every resume paid for it again. Such a network is now recorded
as unmeasurable and skipped on resume; three in a row stop the run as a fault of the
environment, with nothing recorded against them.

**The price did not come from a measurement.** The plan priced 9,000 question-runs at a flat
12,000 tokens a question: $151 on Claude Haiku 4.5. Nothing committed measured that figure,
and the rehearsal, which draws tokens at v1's scale, spent 8,044 a question. The plan now
prices the range committed runs have cost, 4,871 tokens a question (the designer's shape on
20 select questions, only three of them aggregates) to 9,946 (twelve networks on the
seventeen): $61 to $125 on Haiku, $123 to $251 on Sonnet 5, $20 to $40 on Gemini
Flash-Lite.

**Four statements in these documents were stronger than their evidence**, and are corrected
where they stand: the holdout's 90% had no baseline, and a random network scores 85.5%; the
ablation's 62% matches a rule with no training; the permutation null on a tied objective is
not weak for the reason given; and a constant reply is not worthless on the judge-plus set.
The power statement for the judge set now says which gap reaches significance and which is
found four times in five.

## Two live reruns, and the head-to-head they led to

On 2026-09-29 the designer's shape and `mut:reassign_model` 6859dd, the evolved network
with 33% fewer tokens on the seventeen, were asked judge questions on a free Gemini key.
The raw logs are in `results/live/2026-09-29/`. They are not in the fitness cache and
change no committed measurement.

| Run | Questions | Designer's shape | 6859dd |
| :-- | :-- | :-- | :-- |
| 1 | J001 to J020 | 17 / 20, one unfinished (a 503), 68,562 tokens, $0.023 | 18 / 20, 164,660 tokens, $0.055 |
| 2 | J021 to J036 | 15 / 16, 99,746 tokens, $0.040 | 15 / 16, 161,772 tokens, $0.062 |

On questions neither network was chosen on, the accuracy was level and the evolved network
spent about twice the tokens and dollars. Three things in the data explain more than the
headline does.

**The second run was not a comparison.** The free quota of `gemini-3.1-flash-lite`, the
model every worker and the designer's router run, was spent before it started, and failover
moved every agent of both networks onto `gemini-3.5-flash-lite`, the model 6859dd's router
already ran. The one difference between the two networks was erased: the run measured the
designer's shape against itself plus a copy. Whether the first run swapped part-way is not
recorded. A comparison now pins its models (`ESP_PIN_MODELS=1`): an exhausted model stops
the run instead of being replaced. Both networks also replied "bridge closure" to J036,
whose key is "a bridge closure", and were scored wrong; an answer named without the key's
leading article is now accepted.

**The copy is dead weight, and it sets the noise floor.** `split_agent` gives a specialist
a twin with identical instructions, description, tools and model, and no operator ever
makes them diverge. Five of the twelve committed networks carry one. Removing it from two
of them, `deca12e` and `bb3340f`, gives back the designer's genome exactly, and both scored
15 / 17 to the designer's 14 / 17: the same capability, one question apart. A one-question
lead on the seventeen is inside what one draw of a network varies by.

**What is left is the router's model.** The two networks ahead of the designer that a copy
does not explain both promoted the Coordinator and left every worker on the cheap model.
Pruning the committed best, `3bf9c00`, gives the designer's network with a stronger router
and nothing else (`esp/genome/prune.py`). That is the claim the search's data can still
support. Tested on questions it was not chosen on, it did not hold (stage 1 below).

`make headtohead` tests it: the designer's shape against the pruned champion, both moved
rung for rung onto the configured provider, on the first 100 judge questions, twice each,
interleaved four questions at a time with the order alternating, models pinned, under a
dollar cap enforced on the larger of the provider's reported cost and the list price of the
tokens it reported. The cap is checked before each chunk, pricing it at the dearest chunk so
far (it used the mean, which let a dear chunk through after cheap ones), so a chunk dearer
than any before it can still pass the cap by its own cost. Every chunk is logged as it lands
and a stopped run resumes. On
OpenAI, with the workers on `gpt-5.4-nano` and a promoted router on `gpt-5.4-mini`, the plan
is 400 question-runs estimated at $3.75 against a $4.50 cap. `make headtohead REHEARSE=1`
runs it end to end against a simulated provider for $0.

## The paid runs

Every network was moved onto OpenAI rung for rung, workers on `gpt-5.4-nano` and a
promoted agent on `gpt-5.4-mini`, models pinned. Networks were chosen on the 60
`meridian-select` questions and judged on judge questions from the other half of the
company, both contenders at the same time, every chunk logged in
`results/headtohead/paid-2026-10/`. `tests/test_select_and_judge.py` recomputes the
committed summary and every figure below from those logs. Dollar figures are neuro-san's own
count, every call's input and output tokens at list prices; the cap ran on a more cautious
figure, the larger of that count and a blended estimate, per chunk.

| Stage | What | Result |
| :-- | :-- | :-- |
| 1 | Designer against the pruned Gemini champion (router on `gpt-5.4-mini`), J001 to J100 | 68 / 100 each in the first repeat (the second stopped after 12 question-runs); champion 2.1× the cost per question |
| 2 | Six committed networks and the designer on select | `flat` 51 / 60, designer 47 / 60 |
| 3 | `flat` against the designer, judge × 2 | 155 / 200 against 135 / 200, p = 0.011, equal tokens |
| 4 | Eight children of `flat` on select (seed 20261002, `reassign_model` left out) | `2cc4` 54 / 60 at 3,650 tokens a question; four stopped short of 60 (at 56, 56, 52 and 44 questions) and none could have reached 54 |
| 5 | `2cc4` against the designer, judge × 2 | 153 / 200 against 138 / 200, p = 0.052, 17% fewer tokens |
| 6 | The same pair on P001 to P100, once | 77 / 100 against 68 / 100, p = 0.108, 7% more tokens |
| 7 | Search raised to 10 documents; four networks on select | `2cc4` with its Researcher on `gpt-5.4-mini` 57, `flat` 53, `2cc4` 52, designer 48, of 60 |
| 8 | That network against the designer, judge × 2, 10 documents | 189 / 200 against 168 / 200, p = 0.0007, 37% fewer tokens, 72% more per correct answer |

**The stronger router bought nothing.** Stage 1 is the claim the Gemini search left
standing, and it tied. On the questions both networks missed, the facts are fetched by the
same cheap workers; a better router reads the same wrong reports.

**`flat` is a seed.** It is `seed:flat_pair`, one of the three hand-written networks the
Gemini search started from, and `solo` is another. Stage 2 screened four networks that
search found and two of its seeds, and a seed won. `2cc4` is that seed with its Arithmetic
agent removed by `remove_agent`: one mutation away from a hand-written network. The
Predictor was not used in any paid stage; every child was measured.

**Same shape, different score.** Two children in stage 4 are both a Coordinator over one
searching Researcher, `2cc4` from `remove_agent` and `f8134` from `merge_agents`. They
scored 54 and 48 of 60: their instructions differ. A Predictor built on structural features
cannot see that difference.

**The search tool was capping accuracy.** Read on the select questions only, the misses of
stages 2 and 4 were nearly all "every incident that..." questions. `CorpusSearch` returned
the top 3 documents, "mis-picked" appears in 8 and depot D05 in 4, so the network counted
what it was shown: 3 incidents where the answer was 5. `ESP_SEARCH_RESULTS=10` lifts the
cap. On judge it raised the designer's shape from 69% to 84%. Every result at 3 and every
result at 10 stays in its own stage and is never compared across the two.

**Where the model goes matters more than which model.** With the cap lifted, most misses on
select were arithmetic and counting errors: 84 for 24, 875 for 6,625. Six of the 30 were
refusals or zeros: five on the depot-wide penalty sums (S43, S46, S51) and one count of 0
where the answer was 2. Promoting the Researcher, the agent that reads the documents and
adds them up, took `2cc4` from 52 to 57 of 60 on select and to 94.5% on judge, where
promoting the router in stage 1 had bought nothing.

What stage 8 does not show:

- **How much is structure.** The designer's shape was not measured with its specialists on
  `gpt-5.4-mini`, so the gap mixes a structural change with a model change. The
  [replication](RESULTS.md#replication-on-40-fresh-questions) measured that control on 40
  fresh questions: it gained 2.5 points, and `2cc4` still led it by 12.5.
- **A cheaper network.** Fewer tokens, but on a model 3.7× dearer per token: 72% more per
  correct answer by neuro-san's own count (52% on the cap's more cautious basis).
- **Fresh questions.** J001 to J100 had been asked in stages 1, 3 and 5. They were never
  used to choose. The replication's 40 fresh questions take the judge half's last 16 unused
  aggregates, and both networks scored lower on them, not higher.
- **A fully simultaneous run.** The designer's second repeat partly ran after the evolved
  network had finished.

## Routing each question to a network

Stage 8 ends in a trade. The evolved network is right more often, 94.5% against 84.0%, and
costs 94% more per question. The designer's shape already answers 84% of the questions
alone, so most of that money buys nothing. Every result above prescribes one network for
every question. ESP as published prescribes per context, and here the context is the
question as it arrives:

| ESP | Here |
| :-- | :-- |
| Context | The question's text, read by `esp/route.py::request_features`: entities named, an aggregate, arithmetic, a chain of references, a number asked for. Never `Task.hops` and never the answer, which a router does not have. |
| Actions | The designer's shape on `gpt-5.4-nano`, or `2cc4` with its Researcher on `gpt-5.4-mini` |
| Outcomes | Right or wrong, and dollars |
| Predictor | Per network, a logistic regression from the context to the chance of a right answer |
| Prescription | Send a question to the strong network when the predicted gain is at least a threshold |

The prescription is a threshold, not a learned Prescriptor: with two actions, the
threshold is the whole decision. With four actions a Prescriptor was evolved against the
Predictor ([PRESCRIPTOR.md](PRESCRIPTOR.md)); it did not pass its test.

**Fitted and tuned on select, judged once on judge.** Both networks ran the 60 select
questions in stage 7 and the 100 judge questions twice in stage 8, all with the search at 10
documents, and both logs of each carry the same genome. The Predictor is fitted on select.
The threshold is the cheapest whose leave-one-out routing on select stays within one
question of the strong network: 93.3% there, sending 48% of questions up. Only then is it
applied to judge. `make route` reproduces all of it from the committed logs for $0.

| Judge, 100 questions × 2 | Accuracy | $ per question | $, cost split by seconds | Sent up |
| :-- | :-- | :-- | :-- | :-- |
| Designer's shape alone | 84.0% | $0.00135 | $0.00135 | 0% |
| **Router** | **93.0%** | **$0.00186** | **$0.00189** | 40% |
| One-line rule | 94.5% | $0.00226 | $0.00235 | 71% |
| Strong network alone | 94.5% | $0.00263 | $0.00263 | 100% |
| The same 40%, sent at random | 88.2% | $0.00186 | | 40% |
| Oracle: whichever network was right | 95.5% | | | |

- **The router picks the right questions.** Sending the same 40% up at random scores 88.2%;
  the router's choice scores 93.0%, and p = 0.0005 over 10,000 random routings.
- **It costs 29% less than the strong network for 3 fewer right answers in 200** (186
  against 189). Priced with each chunk's cost split by the seconds each question took, which
  charges hard questions more, it is $0.00189, still 28% less.
- **It does not beat a one-line rule.** "Send it up if it names two or more entities or asks
  across every record" matches the strong network's 94.5% at $0.00226, 14% less (10% with the
  cost split by seconds). The router saves more and gives up three answers; the rule saves
  less and gives up none. Neither beats the other on 100 questions. It is the same pattern
  as the network Predictor, which is level with picking the network with the most agents.
- **What the Predictor learned is readable.** A chain of references raises the cheap
  network's chance most (coefficient +1.81 against +0.75 for the strong one); each named
  entity lowers it (−0.98 against −0.20). On these questions the designer's shape does well
  on a chain of references and worst when a question names several things at once.

What this does not show:

- **Blind features.** The five features were written by hand after reading the select
  questions each network missed. Judge outcomes were never used to fit or tune, but which
  judge questions each network won had already been published in
  `results/headtohead/paid-2026-10/summary.json`.
- **Transfer.** The features are regular expressions over Meridian's phrasing. A router in
  front of real traffic would read an embedding of the question and need its own labelled
  runs.
- **Cost per question as paid.** The provider reports cost per chunk of four questions. The
  average and the split by seconds are two estimates, and both are shown because they
  disagree by up to 4%.
- **A choice between models for one agent.** The two actions are different networks. The
  cleaner test keeps `2cc4` and chooses only the Researcher's model per question. It needs
  `2cc4` on `gpt-5.4-nano` measured on judge at 10 documents, 200 question-runs at about
  $0.25 (its select cost was $0.00126 a question). Nothing serves the router yet; it decides
  from logs.

## Agreement between two runs: a flag, not a gate

The router reads a question before it is answered. Cognizant AI Lab's 2026 work reads the
answer instead. HASSUM (Knowlton, Guha and Miikkulainen, arXiv:2608.14707) samples a worker's
reply several times, measures the semantic entropy of the samples, and has the orchestrator
reprompt or escalate when they disagree in meaning. The ICML 2026 position paper "Agentic AI
orchestration should be Bayes-consistent" (Papamarkou et al., arXiv:2605.00742) asks the
control layer to hold beliefs about what each action will deliver and to choose by expected
utility. `esp/uncertainty.py` puts both to neuro-san networks.

It needs no new runs. Every judge question in stage 8 and every fresh question in the
replication was asked twice of each network, at 10 documents a search, so each network
already has two samples of every answer.

- **Semantic entropy over two samples is one bit.** It is 0 when the two answers mean the
  same and ln 2 when they do not. Two answers mean the same when either states the other's,
  by the scorer's own `score`. On every committed pair that is plain string equality after
  normalising, and a test holds it there, so the choice cannot move a figure.
- **Semantic density is not computed.** It needs an embedding of each answer, and the answers
  are mostly bare numbers. "116" and "136" are close in an embedding and far apart as answers.
- **The gate** runs the cheap network twice, keeps its answer when the two agree, and asks the
  strong network when they do not. The two networks are the routing study's pair, so it has the
  router's bar to beat: the one-line rule.
- **The flag** runs a network twice and marks its answer unsure when the two disagree.

`make uncertainty` prints what was counted in the logs, what was computed from those counts,
and what the logs cannot say, as three separate sections. `results/uncertainty/summary.json`
records the SHA-256 of every log it read.

### Observed: how often a network is right when its runs agree

| | Network | Runs agree | Right if they agree | Right if not |
| :-- | :-- | :-- | :-- | :-- |
| Judge | Designer's shape, all nano | 82 of 100 | 96.3% | 27.8% |
| Judge | `2cc4`, Researcher on mini | 90 of 100 | 100.0% | 45.0% |
| Fresh | Designer's shape, all nano | 30 of 40 | 96.7% | 10.0% |
| Fresh | `2cc4`, Researcher on mini | 35 of 40 | 97.1% | 40.0% |
| Fresh | Designer's shape, specialists on mini | 31 of 40 | 93.5% | 22.2% |

Where two runs agree they are both right or both wrong, so "right" is the share of runs right.
`2cc4`'s two runs agreed on 90 judge questions and were right on 90 of 90. The flag holds on
all three networks and both sets.

| | Judge, 100 questions | | | Fresh, 40 questions | | |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| | Accuracy | $ per question | Sent up | Accuracy | $ per question | Sent up |
| Designer's shape alone | 84.0% | $0.00135 | 0% | 75.0% | $0.00153 | 0% |
| **One-line rule** | **94.5%** | **$0.00226** | 71% | **90.0%** | **$0.00241** | 70% |
| Strong network alone | 94.5% | $0.00263 | 100% | 90.0% | $0.00278 | 100% |
| **Gate** | 92.5% | $0.00318 | 18% | 88.8% | $0.00376 | 25% |
| The rule's hard questions up, its easy ones through the gate | 94.5% | $0.00265 | 71% | 90.0% | $0.00287 | 70% |
| The gate, if knowing agreement cost nothing | 92.5% | $0.00183 | 18% | 88.8% | $0.00223 | 25% |

### Derived: what the counts say about the gate

- **Disagreement picks the right questions.** Sending the same 18% up at random scores 85.9%;
  the gate's choice scores 92.5%, and none of 10,000 random routings did as well
  (p < 0.0001). On fresh, 78.8% at random against 88.8% (p = 0.0001). It picks better than
  the router does: the router sent 40% up to reach 93.0%.
- **It costs too much to find out.** A gate pays for two cheap runs on every question.
  Whatever it then escalates, it costs less than the strong network alone only if the cheap
  network costs less than (1 − d)/2 of it, where d is the share sent up: 0.41 on judge and
  0.375 on fresh. The designer's shape costs 0.515 and 0.551 of `2cc4`.
- **It is dominated on both sets.** The strong network alone and the rule are each at least
  as often right for less money. A dominated policy is never the expected-utility choice,
  whatever a right answer is worth.
- **The rule already knows.** Every question the cheap network's runs disagreed on, 18 of 18
  on judge and 10 of 10 on fresh, names two entities or asks across every record, so the rule
  sends it up anyway. Passing the rule's easy questions through the gate catches nothing and
  costs more.
- **Even free, it does not reach the rule.** If agreement could be known for nothing, the gate
  would cost $0.00183 and still score 92.5%. A cheaper probe of agreement would have to cost
  at most 32% of a cheap run (12% on fresh) to cost no more than the rule, and would still be
  less often right.

### Beliefs fitted on judge, checked on fresh

Each belief is a Beta(1, 1) prior updated on judge, one question at a time, by the share of
its runs that were right. Nothing else is fitted, and nothing was tuned on fresh.

| Belief | Fitted on judge | Observed on fresh | Fresh questions |
| :-- | :-- | :-- | :-- |
| Cheap network right, its runs agreeing | 95.2% | 96.7% | 30 |
| Strong network right, the cheap runs agreeing | 97.6% | 98.3% | 30 |
| Cheap network right, its runs disagreeing | 30.0% | 10.0% | 10 |
| Strong network right, the cheap runs disagreeing | 72.5% | 65.0% | 10 |
| The gate's accuracy | 89.5% | 88.8% | 40 |

- **The agree side held; the disagree side was too hopeful.** On fresh the questions the cheap
  runs disagreed on were harder than on judge, for both networks: 2 runs right in 20 for the
  cheap one. The gate's accuracy, predicted from judge and fresh's own share of agreement, came
  within a point.
- **The decision after two runs is the gate's, at any sensible price.** With these beliefs,
  sending a question up on disagreement raises expected utility when a right answer is worth
  more than $0.0062, at the strong network's judge price. Sending it up when the runs agree
  pays only above $0.1103. Between the two, the expected-utility rule is exactly the gate's
  rule. What fails is the price of the second run, not the decision made with it.

### Where agreement is wrong

The cheap network agreed on a wrong answer on J004, J035 and J087 in judge and F11 in fresh.
All four ask for a sum or a difference across records: two of them a penalty difference
between two incidents, two the total hours late across every incident on a depot's contracts.
The search is a deterministic coded tool, so a second run reads the same documents and makes
the same mistake. HASSUM draws the same boundary: semantic uncertainty helps when failures come
from ambiguity, and much less when they come from retrieval or logic.

What this does not show:

- **A cheaper probe.** Whether resampling one agent's reply, instead of the whole network,
  keeps the signal. Nothing here resampled less than a whole run. With this pair that probe,
  inside the network, is the only form of the gate that could pay, and it is what a neuro-san
  uncertainty middleware would do.
- **More than two samples.** Every question was asked exactly twice, so the entropy is one bit.
  More samples would grade it and cost more: a gate of k runs costs at least k cheap runs.
- **Fully unseen fitting questions.** The beliefs were fitted on judge, whose questions had been
  asked in earlier paid runs and whose per-question winners were published. Nothing was tuned
  there beyond counting, and the check is on fresh.
- **Another question world.** Every question is Meridian's.

## Inside a run: the penalty questions

The uncertainty study left two questions that no committed log can answer: which agent gets a
wrong answer wrong, and what one agent's reply costs beside the whole run's. Both start from
the same place, because the errors are not spread evenly.

**One kind of question holds most of the errors.** Sixteen of the 140 judge and fresh
questions charge two or more incidents at their own contracts' penalty rates: a difference
between two incidents' penalties, or a depot's total. For the designer's shape they
hold 30 of its 52 wrong runs, and for `2cc4` 14 of its 19. `2cc4` is right on 18 of their 32 runs; the
designer's shape on 2.

| Multi-incident penalty questions | Right | Rates only | Missed incidents | Wrong by 10x or more | Arithmetic |
| :-- | :-- | :-- | :-- | :-- | :-- |
| Judge, designer's shape | 2 of 16 | 3 | 0 | 2 | 9 |
| Judge, `2cc4` | 9 of 16 | 0 | 0 | 0 | 7 |
| Fresh, designer's shape | 0 of 16 | 2 | 0 | 5 | 9 |
| Fresh, `2cc4` | 9 of 16 | 0 | 2 | 1 | 4 |

**What each wrong number is** (`esp/autopsy.py`, `make autopsy`, $0). The world is generated,
so every incident's hours late and every contract's rate per hour are known, and a test
recomputes all 16 answer keys from them. A wrong number is checked, in order, against:

- **rates only**: the difference or sum of the contracts' rates, never multiplied by hours;
- **missed incidents**: the sum of some incidents' penalties and not others, which is what a
  search that never returned a document gives;
- **wrong by 10x or more**, and otherwise **arithmetic**.

At most 2 of 60 wrong runs are missed incidents, and that is an upper bound: a slip can land on
a partial sum. Nearly every miss is arithmetic over numbers the network had. Both of the cheap
network's confident misses on this kind, J004 and F11, answered twice the same way, are the
difference of the two rates: 4375 − 3875 = 500 and 5000 − 1875 = 3125. It found both
contracts and never multiplied by the hours. (J035 and J087, its other two confident misses,
are hours-late totals, not penalties.)

**What the logs cannot say, and the trace can.** Every measurement here reads a network from
outside: its answer and one usage total. neuro-san's token counter reports more. When an agent
below the front man finishes, it sends an AGENT message with the usage of its subtree, its own
calls and those of every agent it called; the front man sends the request total last, with a
per-model breakdown. The runner kept only that total. `esp/trace.py` keeps every message and
takes the subtrees apart: an invocation's own usage is its subtree less the subtrees of the
nearest invocations below it that reported. Coded tools call no model and report nothing. The
parts add back to the request total, and an invocation whose own usage comes out negative is
flagged rather than clipped.

`make trace` asks the 16 penalty questions and two controls that both networks got right, of
both networks, on stage 8's settings, and refuses if either network is not the genome stage 8
measured. It is plan only unless `GO=1`, about $0.07 at stage 8's prices, and appends each
question as it lands. It answers:

- **Which agent produced the wrong number**, and from what it was handed: the Researcher's
  documents, a specialist's summary, or the front man's sum.
- **The front man's own share of a run's dollars.** Its last call writes the answer, so that
  share bounds what resampling only its reply would cost. A gate in front of `2cc4` costs no
  more than the one-line rule only if that probe costs at most 32% of a cheap run.

Nothing here has been traced yet: the container this was built in had no provider key.

## What measurement changed

Every item here was found by running the system, not by reasoning about it. Most of
them were bugs that made a *good* topology score zero — the one failure mode that
does not announce itself, because a search that is being lied to still produces a
smooth curve.

**The top agent was not the front man.** `to_hocon()` emitted agents alphabetically,
but neuro-san takes the *first* entry in `tools` as the front man. Ordering was therefore
not cosmetic — it decided which agent the request entered through. `designer_shaped`, the
baseline the whole experiment compares against, ran with `ContractSpecialist` in front
and still scored 0.82; `flat_pair` ran with `Arithmetic` in front, which answered *"you
did not provide any numbers or an operation"* to all seventeen questions and scored
**0.00**. Neither had ever been run as written. With the fix, `flat_pair` scores 0.82 —
it was never a bad topology.

**The cost objective had no gradient.** `TOKEN_SCALE` was 60,000 while the cheapest
possible topology — one agent, one tool — spent over 250,000 tokens on the task set, both as
the runner then counted them.
Every candidate sat past the cap, so `min()` clipped them all to the same penalty: a
network costing 300k and one costing 900k scored *identically* on cost. The run would
have printed a Pareto front and called itself multi-objective while optimising accuracy
alone. Two tests now pin the property rather than the constant.

**Rate limiting starved the agents it paced.** `Bucket.acquire()` blocks with
`time.sleep`, and it was being called from an `async` call site. neuro-san runs agents on
asyncio, so every pacing wait froze the whole event loop — every concurrent agent at
once, each still spending its own `max_execution_seconds`, then all cancelled together.
Ruff's `ASYNC251` is what caught it.

**Free-tier quota is per-model, and there are two of them.** A per-minute rate *and* a
per-day cap, both applied per model, and they need opposite responses: a per-minute limit
clears by waiting, so the limiter sleeps on it; a per-day cap never clears within a run,
so sleeping on it burns the clock and every candidate after it scores zero. They are told
apart by the `quotaId` in the 429 payload. `esp/eval/ratelimit.py` paces every call
through a per-model sliding window, because a 429 returns as an agent error and teaches
the search that a good topology is bad.

**The service recorded the wrong exhausted model.** A wake that hit the daily cap
reported an empty exhausted list, because it matched the error text against the failover
ladder — and the model that actually failed was the *network default*, which is not a
ladder member. Every wake for the rest of that day would have spent its first calls
rediscovering the same dead model. The name is now read out of the provider's own 429.

**The published package was missing a piece.** `reportlab` — needed to build the PDFs
this repository documents as deliverables — was in no dependency list at all. It kept
working here because a developer venv had it from something else, which is precisely why
this class of bug survives: a machine that already has a package can never detect a
missing declaration, and CI is the only place that installs from the list alone. Anyone
cloning this cleanly would have got a project that could not build its own report.

**The image could not run the service it was documented as running.** The `Dockerfile`
copied `esp/`, `scripts/` and `tests/` — not `apps/` and not `registries/`. The manifest
*is* the service, and it was not in the image, so `docker compose up -d` was a documented
command that could not work. `tests/test_container.py` now parses both files and checks
every path the documented commands need; five of its eight tests fail against the
previous versions.

**The first task set had no headroom.** A single agent with a single tool scored **1.00**
on the original 13 questions — perfect, including three-hop joins and arithmetic. There
was nothing for evolution to improve. The corpus was widened from 40 documents to 124,
retrieval narrowed from five results to three, and four-hop and aggregate shapes added.
An experiment whose baseline is already perfect measures nothing.

## Prior art

### The two papers this sits directly on top of

**ESP.** *Effective Reinforcement Learning through Evolutionary Surrogate-Assisted
Prescription* — Francon, Gonzalez, Hodjat, Meyerson, Miikkulainen, Qiu, Shahrzad, GECCO
2020 ([arXiv:2002.05368](https://arxiv.org/abs/2002.05368)). This repository is named
after it, so the departure has to be stated first rather than found:

> **In the paper the Prescriptor is a neural network, evolved to maximise the surrogate's
> predictions. Here there is no learned Prescriptor at all.** Prescription is seven
> mutation operators plus elite selection over measured fitness. One learned model, not
> two.

That is a real difference, not a detail. What is faithful is the Predictor's role and the
sample-efficiency argument: evaluate cheaply on a surrogate, spend real evaluations only
on the elite. The paper's surrogate is "a random forest or a neural network trained with
gradient descent", so a `GradientBoostingRegressor` is squarely in family.

**LEAF.** *Evolutionary Neural AutoML for Deep Learning* — Liang, Meyerson, Hodjat, Fink,
Mutch, Miikkulainen, GECCO 2019. LEAF evolves network **architectures and size**, not just
hyperparameters, and reports that architecture optimisation beats hyperparameter
optimisation while shrinking the network.

**LEAF is the closer relative, and the more honest lineage.** This evolves the topology of
an agent network and the model assigned to each agent, scored against a multi-objective
fitness that prices accuracy, tokens and size — which is LEAF's shape, one level up, with
agents where LEAF had layers. Calling the whole thing "ESP" overstates the
Prescriptor half and understates what it actually resembles.

### Automated agent architecture search

A crowded, fast-moving field: ADAS (meta-agent
plus archive), AFlow (MCTS over operator graphs), GPTSwarm (RL over edge probabilities),
MaAS and AutoMaAS (agentic supernets), AgentSquare (modular design space), EvoMAS
(evolutionary generation of multi-agent systems), Promptbreeder. **The idea of searching
agent architectures is not new here, and neither is the surrogate.**

This section previously claimed the surrogate-assisted variant as a contribution, on the
grounds that *"the systems above do not use"* it. That was wrong.
**AgentSquare (ICLR 2025) introduces a performance predictor implementing an in-context
surrogate model, precisely so it can skip unpromising candidates without paying for a real
evaluation** — the same idea, published first, and it was not in the list above. Predictor-
based screening for agentic workflows is an established technique, not an insight of this
repository.

What is actually left, once that is subtracted:

- **No fitness function for neuro-san exists.** Verified against neuro-san 0.6.96: zero
  occurrences of fitness, genetic, evolve, pareto or surrogate anywhere in the package,
  and no comparative scoring between topologies in neuro-san-studio either.
  `agent_network_designer` generates a network; nothing measures one.
- **neuro-san does contain evaluators, and they are not this.**
  `neuro_san/test/evaluators/` holds `assertIn` / `assertLess` style assertions that check
  one network's answer in an integration test. That is pass/fail regression testing of a
  single network, not a scalar objective over a population, and the distinction is the
  whole project. Claiming neuro-san "has no evaluation" is false; claiming it has no
  *fitness function* is true.
- **neuro-san already ships ESP — at the other level.**
  neuro-san's own `esp_decision_assistant` registry is an agent network that uses ESP's
  Context/Actions/Outcomes framing to help a *person* make a decision ("Should I buy a new
  car or lease one?"), with prescriptor and predictor agents inside it. Cognizant AI Lab's
  own *NeuroSAN+NeuroAI* (Miikkulainen, Fink, Francon et al., 2025) works at that level
  too. There, ESP is what the agent network **does**. Here, ESP is what **designs** the
  agent network. Same vocabulary, opposite direction, and anyone from that lab will ask
  which one this is within a minute.

So the honest contribution is narrow and it is engineering, not research: a working,
measured fitness function for neuro-san topologies, a budget-aware service that can
actually run one on a free tier, and the bugs that only running it could find.
