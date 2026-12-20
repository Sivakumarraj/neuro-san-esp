# Results

Every measured result behind the [README](../README.md), with the detail the README leaves out.
The historical regression checks compare published figures with committed logs
(`tests/test_select_and_judge.py`, `tests/test_route.py`, `tests/test_docs.py`).
[FINDINGS.md](FINDINGS.md) has the failure analysis,
and [DESIGN.md](DESIGN.md) how each part works.

## Local network checks

On 20 December 2026 the Linux CPU run used Python 3.12, Neuro-SAN 0.7.5 and llama-cpp-python 0.3.38.
[Search](../results/verification/2026-12-20/search.json) generated 188 distinct structural
proposals from a requested 200 with seed 20260821. The token predictor was gated out.
Five designs tied at 0.8375. This is a prediction on historical data.

A Chromium [paired run](../results/verification/2026-12-20/pair.json) on T01 selected
`4b24e8ebf466e46c` and parent `cd06778520823bc3`. Both answered A. Okonkwo instead of J. Vasquez.
The separate [proposal](../results/verification/2026-12-20/genome.json) and
[parent](../results/verification/2026-12-20/parent.json) browser runs each used four calls and 2,498 tokens.
Their exported HOCON files passed Neuro-SAN validation and matched the digests in the reports.
Both took the same Coordinator, DepotSpecialist and CorpusSearch path despite the different files.

The [local study](../results/verification/2026-12-20/study.json) tested a single additional question,
F01, asking for D03 loading bays. It used six allowed attempts per network and 16 calls in total.
The correct answer was six. Each configuration ran once.

| Selection | Graded correct | Calls | Tokens |
| --- | --- | --- | --- |
| First ranked | No | 4 | 2,579 |
| Parent | No | 4 | 2,579 |
| Uniform random | Yes | 4 | 2,358 |
| Designer | No | 4 | 2,226 |

These examples test execution and identity. They provide no estimate of savings on new domains.
The Qwen adapter uses a custom chat prompt. This tiny local model can ignore tools or invent facts.
No cloud credential, hosted deployment or paid search was tested here.

The [FLAN rerun](../results/verification/2026-12-20/reader.json) used 51 additional calls.
Best match, top three and linked retrieval scored 2, 1 and 11 out of 17 respectively.
These are separate single-reader measurements.

The [offline replay](../results/verification/2026-12-20/replay.json) used 20 orderings and five folds.
Failure-directed, uniform and random selection all scored 260/260 on the 13 complete tasks.
On the 16 Designer-answered tasks they scored 266/320, 266/320 and 274/320.
These repeated observations share questions. They are not 320 independent trials.
The standalone penalty verifier passed 62 checks across three worlds.
Regenerate the full archive with `python scripts/repair_experiment.py benchmark`.
The committed replay summary omits per-fold rows and the separate output repair experiment.

## Linked local reader

On 15 December 2026, [51 local calls](../results/verification/2026-12-15-linked.json)
covered the same 17 Meridian fitness questions in each mode. Run
`python scripts/verify_reader.py --linked` with the pinned checkpoint.

| Retrieval | Graded correct | Exact matches | Reported tokens |
| --- | --- | --- | --- |
| Best match | 2/17 | 1 | 1,029 |
| Top three | 1/17 | 0 | 2,174 |
| Follow record links | 11/17 | 11 | 1,094 |

The experimental mode follows the first explicit ID or the top search result
through at most three records. For city, manager, goods and loading bay questions
it selects the relevant field before generation. This changes retrieval and
prompt content together. Field rules were developed on these questions.
All six aggregation and arithmetic questions failed. Exact matches ignore case
and surrounding whitespace. The grader and checkpoint were unchanged.
This development result says nothing about unseen tasks or cloud network quality.

## Local reader experiment on 13 December 2026

The [paired record](../results/verification/2026-12-13-reader.json) contains 34 actual
Neuro-SAN calls to FLAN-T5 Small on the same 17 fitness questions. With one retrieved
document, T01 and T08 passed, using 1,029 reported tokens across all questions. With
three documents, only T01 passed, using 2,174 reported tokens in total. No trials were
dropped. Only T08 with one document exactly matched its canonical answer after trimming
and case folding. T01 included unrelated text that the name grader accepts.

This measures a single local reader on the fitness set. It gives no evidence about
the relative quality of the Designer and 2cc4 networks. See the
[reviewer guide](REVIEWER.md) for the model, tokenizer limits and reproduction command.

## December verification

The [13 December run](proofs/2026-12-13.md) ranked 200 candidates offline,
checked the services and exercised simulated recovery. The last live
[Meridian Review](../results/meridian-review/gemini-2026-11-30.json) remains
30 November. No new provider scores were collected.

For C3, the published 37.1% token reduction and 47.1% cost reduction use
chunk-level comparisons. Dividing total usage by each arm's own observed
trial count gives 38.7% fewer tokens and 48.3% lower reported cost per trial. The denominators differ.
Matching on question and repeat leaves 188 common trials, with 176 correct
for C3 and 151 for Designer. This descriptive check leaves the original
analysis and its missing-run sensitivity check intact.

## Better on all four at once

The third test, [ALL-FOUR.md](ALL-FOUR.md), pushed before any of its networks ran. Three
candidates were tried on select beside the designer's shape at the same hour, and the one
the plan's rule chose was judged on judge and fresh against the same five pass marks as the
two earlier tests. It passes all five on judge.

| Select, 60 questions once each, 7 November | Accuracy | Tokens per question | Cost per question |
| --- | --- | --- | --- |
| Designer's shape, all `gpt-5.4-nano` | 75.0% | 5,681 | $0.001474 |
| c1: `2cc4` on nano, Calculator on the Coordinator | 91.7% | 5,776 | $0.001455 |
| c2: `2cc4`, Researcher on `gpt-4o-mini` | 90.0% | 2,828 | $0.000627 |
| c3: `2cc4`, Researcher on `gpt-4o-mini`, Calculator on the Coordinator | **93.3%** | 4,055 | $0.000854 |

c1 used more tokens than the designer's shape, so only c2 and c3 were eligible, and c3, the
more accurate, was judged. That choice was committed before c3 met a judge or fresh question.

| Judge, 100 questions × 2 (the test) | c3 | Designer's shape |
| --- | --- | --- |
| Accuracy | **93.5%** (187/200) | 80.3% (151/188) |
| Tokens per question | **3,344** | 5,458 |
| Cost per question | **$0.00072** | $0.00140 |
| Cost per correct answer | **$0.00077** | $0.00175 |
| Agents | **2** | 4 |
| Token fitness | **+0.9192** | +0.7757 |
| Dollar fitness | **+0.9292** | +0.7917 |

| Fresh, 40 questions × 2 (the replication) | c3 | Designer's shape |
| --- | --- | --- |
| Accuracy | **88.8%** (71/80) | 75.0% (60/80) |
| Tokens per question | **4,184** | 5,796 |
| Cost per question | **$0.00089** | $0.00151 |
| Agents | **2** | 4 |
| Token fitness | **+0.8688** | +0.7214 |
| Dollar fitness | **+0.8814** | +0.7383 |

- **Judge: all five hold.** Accuracy +14.5 points with a 95% interval of +8.0 to +21.0, right
  more often on 23 questions against 3, sign test p = 0.0001. Tokens −37.1%, lower in 23 of
  25 chunks (Wilcoxon p = 8.3e-07). Dollars −47.1%, lower in all 25 (p = 6e-08).
- **The missing runs.** The key ran out of credit with 12 of the designer's 200 judge runs
  left, its second pass over J089 to J100, so its figures above are over 188 runs. Filled in
  as favourably to it as possible, all 12 right at no tokens and no cost, the designer
  reaches 81.5% and the verdict stands: accuracy p = 0.0005, tokens p = 5.4e-05, dollars
  p = 2e-06. `esp/all_four.py` computes both and the summary records both.
- **Fresh: cost and tokens hold, accuracy is not significant on 40 questions.** +13.8 points
  (95% interval +1.2 to +27.5), right more often on 9 questions against 4, p = 0.2668. Tokens
  −27.8% (p = 0.014), dollars −41.3%, lower in all 10 chunks (p = 0.002).
- **What changed in the wrong answers.** A near miss is a wrong number within ten times of the
  truth on a question that computes one, which is what a calculator can fix. Of the all-nano
  `2cc4`'s 36 wrong judge runs that morning, 20 were near misses and 11 wrong counts; of c3's
  13, 2 and 5; of the designer's shape's 37 that afternoon, 14 and 14. The fall in wrong counts
  is no calculator's doing and may be the `gpt-4o-mini` Researcher's.
- **The designer's shape moved between runs.** It scored 168/200 on judge in the morning and
  151/188 in the afternoon at the same settings. Only the same-hour pair is compared, as the
  plan fixed.

`make all-four` recomputes every figure here from `results/all-four/`, and
`tests/test_all_four.py` holds this page and the README to them.

## The held-out head-to-head

On questions it was never chosen on, a **two-agent network, with the stronger model on
the one agent that reads the documents, scored 94.5% against 84.0%** for a hand-written
four-agent network in the shape neuro-san's designer builds, using 37% fewer tokens but costing
more.

| 100 judge questions × 2 repeats, search returns 10 documents | `2cc4`, Researcher on `gpt-5.4-mini` | Designer's shape, all `gpt-5.4-nano` |
| --- | --- | --- |
| Accuracy | **94.5%** (189/200; 91, then 98) | 84.0% (168/200; 82, then 86) |
| Tokens per question | **3,250** (−37%) | 5,153 |
| Cost per question | $0.00263 (+94%) | **$0.00135** |
| Cost per correct answer | $0.00278 (+72%) | **$0.00161** |
| Agents | **2** | 4 |

- **Significant.** Right more often on 17 questions against 2: sign test p = 0.0007.
- **Cost is neuro-san's own count**: every call's input and output tokens at the
  provider's list prices, with no cache discount. The dollar cap ran on a more cautious
  figure per chunk (the larger of that count and a blended estimate), on which the gap is
  +71% a question and +52% a correct answer. Earlier versions of this page quoted those.
- **Token and dollar figures were corrected on 10 October 2026.** neuro-san reports a run's
  usage as a total and again per model, and the runner added both, so every token and
  dollar figure published before then was twice the real one. Accuracy, every ratio and
  every fitness value are unchanged. The committed logs are not rewritten:
  `esp/eval/accounting.py` halves an old record as it is read.
- **Chosen on select, judged on judge.** Every change was decided on the 60
  `meridian-select` questions (`2cc4` with the stronger Researcher scored 57/60 there).
  The judge questions come from the other half of the company and were never used to
  choose. They are not fresh: J001 to J100 were also asked in the earlier runs below,
  because the judge half has no unused aggregate questions left to draw.
- **Not a pure structure result.** The winner promotes one agent to a model 3.7× dearer
  per token; the designer's shape was not measured here with its specialists promoted. The
  [replication](#replication-on-40-fresh-questions) measured that control.
- **The benchmark changed.** The search tool returned 3 documents in every earlier run.
  At 3, a question such as "how many incidents were caused by a mis-picked pallet" cannot
  be answered: the word is in 8 documents. With 10 (`ESP_SEARCH_RESULTS=10`), the
  designer's shape rose from 69% to 84% on the same questions. Numbers at 3 and at 10
  are never compared with each other.
- **Where `2cc4` came from.** It is the hand-written `flat_pair` seed with its Arithmetic
  agent removed by the `remove_agent` operator: one mutation, chosen by measurement on
  select. The Predictor was not used in any paid run.

Before the search fix, on all-`gpt-5.4-nano` networks and the same 100 judge questions,
`2cc4` scored 153/200 (76.5%) against the designer's 138/200 (69.0%) with 17% fewer
tokens (p = 0.052). On 100 questions of four kinds no network had been asked before
(P001 to P100: temporal, filtered, compare, unanswerable) it scored 77/100 against
68/100 (p = 0.108), but used 7% more tokens there.

Every measured chunk is committed in `results/headtohead/paid-2026-10/`, and
`scripts/select_and_judge.py` reproduces the networks, the search and the summary
([details](#reproducing-the-head-to-head)). `tests/test_select_and_judge.py` recomputes
every figure in this section from those logs.

## Replication on 40 fresh questions

`make replicate` asked 40 questions no network had been asked (F01 to F40, drawn from the
judge half by `esp/eval/fresh.py` with the judge set's mix), twice each at 10 documents, of
the designer's shape, `2cc4` with its Researcher promoted, and the designer's shape with all
three specialists promoted to `gpt-5.4-mini`. The three ran at the same time, each under its
own dollar cap, and every one of the 240 question-runs finished.

| 40 fresh questions × 2 | `2cc4` | Control: designer's shape, specialists on mini | Designer's shape, all nano |
| --- | --- | --- | --- |
| Accuracy | **90.0%** (72/80; 37, then 35) | 77.5% (62/80; 30, then 32) | 75.0% (60/80; 31, then 29) |
| Tokens per question | **3,342** | 4,493 | 5,773 |
| Model calls per question | **5.62** | 7.39 | 7.47 |
| Cost per question | $0.00278 | $0.00340 | **$0.00153** |
| Cost per correct answer | $0.00309 | $0.00438 | **$0.00204** |

| Kind of question (runs) | `2cc4` | Control | Designer's shape |
| --- | --- | --- | --- |
| Aggregate (32) | **29** | 20 | 23 |
| 1-, 2- and 3-document join (24) | 24 | 24 | 24 |
| 4-document join (8) | **4** | 2 | 0 |
| 6-document join (8) | 7 | 8 | 8 |
| 9-document join (8) | 8 | 8 | 5 |

- **Against the designer's shape**: better on 9 questions, worse on 1 (F12), sign test
  p = 0.0215. Tokens −42%, model calls −25%, cost +81% a question and +51% a correct answer
  by neuro-san's own count (+60% and +33% on the cap's more cautious count).
- **Against the control**: better on 7 questions, worse on 1 (F12), p = 0.0703. Tokens −26%,
  model calls −24%, cost −18% a question and −29% a correct answer. Promoting every
  specialist raised the designer's shape by only 2.5 points, and its aggregates fell from 23
  to 20, so the stronger model alone does not explain the headline.
- **Harder than judge.** Both networks scored lower than on J001 to J100, mostly on the
  four-document joins, which compare two computed penalties: the all-nano designer got none
  of its 8 right, against 60% on judge.
- **One question went the other way.** F12, a six-document join, was answered right in both
  repeats by both designer networks and in one of two by `2cc4`.

Every chunk is committed in `results/replication/fresh-2026-10/1-fresh/`, with
`summary.json` beside it, and `tests/test_replication.py` recomputes this section from them.

## Same model, half the agents

The test [SAME-MODEL.md](SAME-MODEL.md) fixed, and pushed, before the run: `2cc4` (genome
`2cc4231b7d3fb81d`) against the designer's shape (`0378ca26cd9fe977`), every agent of both on
`gpt-5.4-nano`, 10 documents a search, each question twice, both networks at the same hour on
7 November 2026. It passes only if `2cc4` is more accurate, uses fewer tokens, costs less, has
fewer agents and scores a higher fitness. It does not pass.

| Judge, 100 questions × 2 (the test) | `2cc4` | Designer's shape |
| --- | --- | --- |
| Accuracy | 82.0% (164/200) | **84.0%** (168/200) |
| Tokens per question | **4,596** | 5,385 |
| Cost per question | **$0.00119** | $0.00139 |
| Cost per correct answer | **$0.00145** | $0.00166 |
| Agents | **2** | 4 |
| Token fitness | +0.7999 | **+0.8128** |
| Dollar fitness | +0.8134 | **+0.8285** |

| Fresh, 40 questions × 2 (the replication) | `2cc4` | Designer's shape |
| --- | --- | --- |
| Accuracy | **80.0%** (64/80) | 70.0% (56/80) |
| Tokens per question | **5,560** | 5,700 |
| Cost per question | **$0.00142** | $0.00148 |
| Cost per correct answer | **$0.00177** | $0.00212 |
| Agents | **2** | 4 |
| Token fitness | **+0.7766** | +0.6717 |
| Dollar fitness | **+0.7929** | +0.6884 |

- **Judge: cheaper, not more accurate.** Tokens −14.6%, lower in 17 of 25 chunks (Wilcoxon
  p = 0.027); dollars −14.6%, lower in 18 (p = 0.0087). Accuracy −2.0 points with a 95%
  interval of −7.5 to +3.5: right more often on 8 questions against 12, sign test p = 0.5034.
  Accuracy and fitness fail; tokens, cost and agents pass.
- **Fresh: more accurate, not cheaper, neither significantly.** Accuracy +10.0 points (95%
  interval −3.8 to +23.8; 11 questions against 5, p = 0.2101); tokens −2.5% (p = 0.92) and
  dollars −4.3% (p = 0.85). Fresh was the replication, run beside the test and partly seen
  while the plan was written, so it cannot rescue the test.
- **So the shape is a saving, not a gain.** With the model held equal, two agents answer about
  as well as four for about 15% less on judge. The headline's accuracy comes with the stronger
  model on the Researcher.
- **The same networks, a fortnight apart.** The designer's shape scored 168/200 on judge on
  7 November and 168/200 in October; on fresh it scored 56/80 against 60/80. `2cc4` with its
  Researcher promoted, run on fresh the same day (`results/structure/fresh-nano-2026-11/evolved.jsonl`),
  scored 70/80 at 3,148 tokens a question against 72/80 at 3,342 in October.
- **Cost** is neuro-san's own count at list prices, as everywhere on this page. Tokens and
  dollars are tested over the four-question chunks, each chunk's two repeats averaged, because
  the provider reports usage per chunk and not per question.

`make same-model` recomputes both tables and every test from the logs in `results/structure/`,
`tests/test_same_model.py` holds this page to them, and `make same-model-run GO=1` repeats the
run (about $0.60 for the pair on judge).

## Choosing the Researcher's model per question

The test [MODEL-ROUTER.md](MODEL-ROUTER.md) fixed: `2cc4` with its Researcher on `gpt-5.4-nano`
(`2cc4231b7d3fb81d`) or on `gpt-5.4-mini` (`47322479eb9cba1e`), chosen per question by
`esp.route.Router` fitted on select, at no more cost a question than the designer's shape
there. The same five pass marks as the same-model test. It does not pass.

| Select, 60 questions, stage 7 | `2cc4`, nano | `2cc4`, Researcher on mini | Designer's shape |
| --- | --- | --- | --- |
| Accuracy | 86.7% | 95.0% | 80.0% |
| Cost per question | $0.001263 | $0.00279 | $0.001367 |

- **The budget is 4 questions of 60.** Sending more than 4 up costs more a question than the
  designer's shape. Mini beat nano on 6 select questions and lost on 1, and the Predictor's
  single top-ranked question is one mini got wrong; its next group is 14 questions. No
  threshold within budget scores better than sending nothing up, so the router sends nothing
  up, and on judge it is `2cc4` on nano: 82.0% against 84.0%, tokens and dollars 14.6% lower.
  Accuracy and fitness fail; tokens, cost and agents pass.
- **The strong action, measured again on judge the same day** (`results/router/judge-2026-11/`),
  scored 95.5% (191/200) at 3,020 tokens and $0.002431 a question, against 94.5% (189/200) at
  3,250 tokens in October.

Not a test: the routing that knows every answer, sending up the questions mini wins most while
the cost a question stays at or below the designer's shape's. It is computed on the questions
it is reported on, and bounds what any Predictor could do with these two networks.

| Knowing every answer, within the designer's cost | Sent up | Accuracy | Cost per question | Against the designer's shape |
| --- | --- | --- | --- | --- |
| Judge, mini measured 7 November | 17 | 94.5% | $0.001384 | better on 18, worse on 1, p = 0.0001 |
| Judge, mini measured in October | 15 | 93.0% | $0.001387 | better on 16, worse on 2, p = 0.0013 |
| Fresh | 3 | 87.5% | $0.001481 | better on 12, worse on 2, p = 0.0129 |

So the two networks leave room to beat the designer's shape on accuracy at no more cost a
question, and the question-text Predictor does not find it. `make model-router` recomputes every
figure here from the logs, and `tests/test_model_router.py` holds this page to them.

## A learned Prescriptor, question by question

The test [PRESCRIPTOR.md](PRESCRIPTOR.md) fixed: ESP with both of its learned models. Per
network, the Predictor is `esp.route`'s logistic regression from a question's text features to
the chance of a right answer. The Prescriptor is a neural network from the same features to
one of four networks, evolved against the Predictor with NSGA-II on accuracy and cost together
(`esp/prescriptor.py`). The one judged is the most accurate on the front, by the Predictor,
whose predicted cost a question is within the designer's shape's. It does not pass.

| Action | Network | Genome |
| --- | --- | --- |
| `designer` | the designer's shape, every agent on `gpt-5.4-nano` | `0378ca26cd9fe977` |
| `2cc4-nano` | `2cc4`, every agent on `gpt-5.4-nano` | `2cc4231b7d3fb81d` |
| `2cc4-mini` | `2cc4` with its Researcher on `gpt-5.4-mini` | `47322479eb9cba1e` |
| `c3` | `2cc4` with its Researcher on `gpt-4o-mini` and a calculator on its Coordinator | `f4e9e494442f9888` |

On select the budget is the designer's shape's $0.001367 a question, and the static
prescription, the most accurate single network within it, is `c3`. The chosen prescriptor
sends 15 of the 60 select questions to `2cc4-mini` and 45 to `c3`, the same 15 in all 20 seeds.

| | Sent to `2cc4-mini` | Prescriptor | `c3` alone | Better on, worse on, p | Same shares at random | Cost against `c3` |
| --- | --- | --- | --- | --- | --- | --- |
| First turn, judge | 34% | 96.0% | 93.5% | 4, 1, p = 0.375 | 94.2%, p = 0.1235 | +77.6% |
| First turn, fresh | 38% | 91.2% | 88.8% | 2, 0, p = 0.5 | 88.3%, p = 0.1811 | +60.4% |
| Second turn, fresh | 40% | 90.0% | 88.8% | 5, 4, p = 1.0 | 88.2%, p = 0.335 | +79.6% |

- **It is not better than `c3` alone.** On judge it scores 96.0% against 93.5%: right more
  often on 4 questions and less often on 1, p = 0.375, at $0.001285 a question against
  $0.000724.
- **Its choice of questions cannot be told from chance.** The same shares handed out at random
  score 94.2% on judge (p = 0.1235).
- **Against the designer's shape it holds four marks of five.** Accuracy (96.0% against 84.0%,
  p < 0.0001), tokens (−40.2%), agents and fitness hold. Dollars do not: 7.7% lower, and lower
  in only 13 of the 25 chunks (p = 0.4108).
- **The second turn of the loop changed nothing.** With the judge outcomes added to the
  training data, 160 questions, the prescriptor scores 90.0% on fresh against `c3`'s 88.8%:
  better on 5 questions, worse on 4.

Not a test: knowing every answer, the four networks answer every judge question at $0.00087
each, and 97.5% of the fresh questions at $0.001078. That is a bound on any Predictor for these
four networks, computed on the questions it is reported on.

So the answers are there to be had for less than the designer's shape costs, and five features
of a question's text do not say where. `make prescriptor` recomputes every figure here from the
logs, and `tests/test_prescription.py` holds this page to them.

## Reproducing the head-to-head

Put your key in `.env` (gitignored):

```bash
OPENAI_API_KEY=sk-...your-key...
ESP_PROVIDER=openai
ESP_DEFAULT_MODEL=gpt-5.4-nano
ESP_MODEL_TIERS=gpt-5.4-nano,gpt-5.4-mini
ESP_PIN_MODELS=1          # a failing model stops the run instead of being swapped
```

```bash
python scripts/select_and_judge.py networks            # every network and its hash; $0
python scripts/select_and_judge.py mutants             # the search's 8 children of flat
python scripts/select_and_judge.py measure 2cc4 --suite judge --out runs/r1 --go &
python scripts/select_and_judge.py measure designer --suite judge --out runs/r1 --go
python scripts/select_and_judge.py summary results/headtohead/paid-2026-10
```

For the headline run add `ESP_SEARCH_RESULTS=10` to `.env`, and run the evolved network as
`measure 2cc4 --promote Researcher --suite judge --repeats 2`. `--suite judge-plus` asks
P001 to P100. Both networks run at the same time, each under its own dollar cap, so the
pair can spend up to twice the cap. A stopped run resumes from its log, and refuses a log
measured on other questions or at another search width.

| Stage | Measured | Outcome |
| --- | --- | --- |
| 1 | `make headtohead GO=1`: the designer against the Gemini champion | 68 / 100 each (the second repeat stopped after 12 question-runs); the champion cost 2.1× per question |
| 2, 3 | Six committed networks and the designer on select (four found by the Gemini search, two hand-written seeds); the best on judge × 2 | `flat` (the `flat_pair` seed): 77.5% against 67.5% (p = 0.011), equal tokens |
| 4, 5 | One search generation from `flat` (8 children, four stopped short of 60) on select; the best on judge × 2 | `2cc4`: 76.5% against 69.0% (p = 0.052), 17% fewer tokens |
| 6 | `2cc4` and the designer on P001 to P100, once | 77 against 68 (p = 0.108), 7% more tokens |
| 7 | Search fixed to 10 documents; three networks and `2cc4` with its Researcher promoted, on select | 57, 53, 52 and 48 of 60 |
| 8 | The best of stage 7 and the designer on judge × 2 | the headline: 94.5% against 84.0% (p = 0.0007) |

The designer scored 67 to 70 of 100 in every run at 3 documents, so about ±2 questions is
run-to-run noise. Stages are numbered as their logs are, and stage 0 was a four-question
check. By neuro-san's own count, stages 0 to 5 cost $2.31 for 1,888 question-runs and stages
6 to 8 $1.42 more ($2.59 and $1.55 on the cap's basis).
[The paid runs explained](neuro-san-esp-Paid-Runs.pdf) walks through stages 0 to 5; it
was written before stages 6 to 8, before the logs were committed and before the token
correction, so its token and dollar figures are twice the real ones.

## Pool benchmark

One search per method is one sample of that method. The pool benchmark measures 120 networks
once on the select questions, compares search strategies over that pool in hundreds of free
replicate searches, tests each against a permutation null (Holm-adjusted), and judges the
winners on the judge questions.

The full run is 9,000 question-runs: about $61 to $125 if every agent ran
`claude-haiku-4-5`, $123 to $251 on `claude-sonnet-5`, and $20 to $40 on
`gemini-3.1-flash-lite`, at 4,871 to 9,946 tokens a question, the range committed runs
have cost. The rehearsal takes about 30 minutes on four cores.

```bash
make pool                # prints the plan and its price; spends nothing
make pool REHEARSE=1     # the whole run against a simulated provider, for $0
make pool GO=1           # measures and judges, and resumes from the cache if stopped
```

## Results of the search on the 17 built-in questions

The first search ran on Gemini. **Twelve networks measured on real model calls, 17 questions
each**, all on `gemini-3.1-flash-lite`:

| | Accuracy | Tokens | Agents | Fitness |
| --- | --- | --- | --- | --- |
| `seed:designer_shaped` — the shape the designer produces | 0.8235 | 192,640 | 4 | 0.7761 |
| `seed:flat_pair` | 0.8235 | 158,037 | 3 | 0.7852 |
| `seed:solo` — one agent, one tool | 0.8235 | 188,858 | 1 | 0.7835 |
| `mut:reassign_model` — cheapest win | 0.8824 | 130,026 | 5 | 0.8453 |
| **`mut:reassign_model` — best measured** | **0.9412** | 179,800 | 5 | **0.8941** |

- **Seventeen questions cannot rank individual networks**, which is why the headline result
  is judged on held-out questions. Selecting on half and judging on the other half, the
  searched winner beats the designer's shape in 90% of 200 splits, but a random network
  from the population does so 85.5% of the time (`make holdout`). On 24 held-out bank
  questions the evolved network answered 21 against the designer's 23 (`make bank-report`).
- **That champion's gain was a stronger router model.** Re-measured on held-out questions
  it tied the designer at 2.1× the cost, so the search was re-run for structure instead.
- **The select set leaves room to rank.** The designer's shape scored 16 of 20 (80%) on its
  first 20 questions, against 96% on the bank.
- **The Predictor beats chance offline.** At nine measurements its rank correlation was
  **−0.333**; trained on nine of the twelve it picks the best of three unseen networks 62%
  of the time against 33% by chance (`make ablation`), level with a rule that picks the
  network with the most agents.

Every number above is recomputed from committed data by a test.
[FINDINGS.md](FINDINGS.md) has the full measurements and the failure analysis.
