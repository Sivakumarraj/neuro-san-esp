# ESP-09 in context

**The test is whether a screening decision saves work without discarding the networks that matter.** Predicting workflow performance, using uncertainty to select networks and estimating the benefit of repairs all have direct precedents. This review proposes comparisons. It provides no evidence of an ESP performance advantage or scientific priority.

All ten requested arXiv records were accessible. The links pin the versions reviewed. The discussion draws on the abstracts and selected methods, results and limitations. Paper findings are the authors’ reports. The review did not reproduce external experiments or establish peer-review status.

## Before execution

**Workflow prediction.** Trirat et al., [Multi-View Encoders for Performance Prediction in LLM-Based Agentic Workflows](https://arxiv.org/abs/2505.19764v2) (Agentic Predictor, §§3–4 and Appendix B.4), encode code, prompts and interaction structure. They evaluate transfer across systems and domains and identify the limits of binary success labels. A topology-only predictor can assign identical scores to different prompts or tools. Compare graph-only features with graph plus task and configuration features on identical splits. Report cost error separately from success ranking.

**Surrogate-assisted search.** A particularly close precedent beyond the original reading list is Jehle and Zehle, [Design and Tuning of Multi-Agent Systems Using Bayesian Evolutionary Optimization](https://arxiv.org/pdf/2610.29276) (Algorithm 1 and Appendix A). Mutation and crossover generate graphs. A Gaussian process estimates quality and uncertainty, then expected improvement selects a graph to execute. This directly overlaps ESP-09. A useful comparison would fix the same proposal pool and compare random selection, predicted mean and expected improvement. Track how many desirable candidates each method misses when the topology family changes.

**Reliability of decisions.** Zhuang et al., [DecisionPivot: A Diagnostic Benchmark for Decision Models in LLM Systems](https://arxiv.org/abs/2610.28522v1) (§3.6), score independently checked contrast groups, probability ordering and empirical coverage. Correct order can coexist with two scores on the wrong side of a cutoff. Fit abstention thresholds on validation groups, freeze them and report held-out coverage alongside error among accepted predictions. Coverage obtained by choosing a cutoff after seeing test labels is retrospective. Model disagreement alone does not establish calibration.

## What evolution strategies establish

Qiu et al., [Evolution Strategies at Scale: LLM Fine-Tuning Beyond Reinforcement Learning](https://arxiv.org/abs/2509.24372v3) (§3), perturb continuous model weights and combine directions using normalized rewards. Dailey et al., [The Evolution Strategies Paradox: Better Models from Worse Perturbations](https://arxiv.org/abs/2611.04113v1) (§§2–5), explain how a combined update can improve the parent even when sampled offspring score worse. A graph search that retains individual offspring has no corresponding weighted direction update. Neither result explains a loss to random topology search. To investigate one, log distinct valid graphs, duplicate proposals, parent-to-child changes in measured fitness and evaluations consumed per gain. Compare methods under both matched evaluation counts and measured total cost.

## During execution and after failure

| Primary source | What it measures or changes | Implication for recovery experiments |
|---|---|---|
| Knowlton et al., [Semantic Uncertainty-Guided Orchestration in Hierarchical Multi-Agent Systems](https://arxiv.org/abs/2608.14707v1) (HASSUM, Fig. 3 and §5.4) | Semantic entropy and density guide interventions. The authors describe a retry that cleared the density threshold while retaining an incorrect premise. | Measure final correctness and harmful interventions. Keep semantic uncertainty from repeated answers separate from variation among surrogate predictions. |
| Meyerson et al., [Solving a Million-Step LLM Task with Zero Errors](https://arxiv.org/abs/2511.09030v1) (MAKER, §3) | Decomposes Towers of Hanoi, filters suspicious outputs and samples votes until a lead is reached. | Test correlated mistakes and count every sample. The demonstration concerns one decomposable task. |
| Chen et al., [Bench2Robust: Scenario-Controlled Recovery for Tool-Using Agents](https://arxiv.org/abs/2608.11977v2) (§2.1) | Controls whether retry, fallback or escalation is appropriate. The underlying completion metric cannot reward correct stopping on impossible tasks. | Score escalation and completion separately. Pair policies on the same failure schedule and include clean runs. |
| Bonagiri et al., [CausalFlow: Causal Attribution and Counterfactual Repair for LLM Agent Failures](https://arxiv.org/abs/2605.25338v1) (§§4–5) | Proposes edits to failed steps and assesses downstream impact through execution where available and predictive modeling elsewhere. | Record which outcomes were actually replayed. Hide future outcome labels and counterfactual scores from the acting policy. |
| Fang et al., [Inference-Time Budget Control for LLM Search Agents](https://arxiv.org/abs/2605.05701v1) (§4.1) | A value-of-information score estimates marginal task value per budget unit under call and token caps. | Compare against a cost-aware rule. Charge for deciding, generating alternatives and retries, including discarded work. |
| Zhang et al., [AgentForesight: Online Auditing for Early Failure Prediction in Multi-Agent Systems](https://arxiv.org/abs/2605.08715v3) (§§2–3) | An auditor sees only the current trajectory prefix and signals a decisive error. Multiple judges annotate error locations. | Score alarm timing separately from repair benefit. Prefix features become available only during execution. |

Two additional precedents narrow the recovery question. [CORA](https://arxiv.org/html/2612.07560) uses paired continuations to learn terminal gain, risk and cost, including the option to retain the default action. [COOP²-Repair](https://arxiv.org/html/2603.00349) anticipates group constraint failures and selects participants for revisions. A worthwhile experiment would ask whether modeling **interactions between two repairs** improves decisions over a cost-aware single-action policy under equal budgets. For the same initial state, measure the interaction as `Q(both) − Q(first) − Q(second) + Q(neither)`, with Q the independently scored terminal quality. Fix action order or test both orders. Reserve those four outcomes for offline analysis. Positive interaction alone does not establish that a policy can predict it.

## Proposed audit of missed candidates

1. Freeze task families, topology groups and a threshold for “valuable” before evaluation. Use a small pool with complete independent labels to establish the exact fraction of valuable candidates rejected. Keep these labels inaccessible to selection and retraining.
2. On expensive pools, randomly sample rejected candidates with recorded nonzero inclusion probabilities. Estimate missed totals by weighting each audited miss by the reciprocal of its sampling probability. The fraction valuable among rejects and the fraction rejected among valuable candidates have different denominators. Report both with uncertainty across independent groups. Without an audit or complete labels, missed value remains unknown.
3. Compare best executed quality at fixed spend. Include training, selection, abstentions sent for execution and audits. Report exhaustive labeling costs separately. Distinguish a retrospective replay from a measured reduction in executions.

## Engineering examples

All five READMEs and the linked files were inspected at the commits embedded in the links. These are design examples. Their programs and proofs were not run as part of this review.

| Pinned source | Transferable practice |
|---|---|
| [lamda-bbo/Agentic-EDA](https://github.com/lamda-bbo/Agentic-EDA/blob/5b759308c4bcb3a9a84216a6b942039772273da6/tests/test_release_suite.py) | Keep evaluator checks independent of solver changes, test malformed artifacts and preserve experimental evidence. Its [release scope](https://github.com/lamda-bbo/Agentic-EDA/blob/5b759308c4bcb3a9a84216a6b942039772273da6/RELEASE_SCOPE.md) identifies omitted commercial backends and intermediate runs. Apply the same disclosure to unavailable evaluators. |
| [jonahlarsen4-a11y/facts-vs-skills](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/tests/test_harness.py) | Test paired scheduling and hard limits offline. Report enforcement of limits separately from task correctness and account for reused scenarios. |
| [jsmy-CTH/why-jepa-can-fail](https://github.com/jsmy-CTH/why-jepa-can-fail/blob/cb374ec23ceb2db6fd827fa88c400dd51a0a979c/lean/PROOFS.md) | Map claims to assumptions and checks. Its counterexample concerns particular representation objectives. In ESP, test whether lower prediction loss can still produce a worse selection. |
| [gen740/sort](https://github.com/gen740/sort/blob/e4dcf9d383fa8b8c2617cef35877a8901678762f/verify.py) | Verify a saved network independently of its generator. Keep a concrete failing input when an edit breaks behavior. |
| [Entract/babbage-difference-engine](https://github.com/Entract/babbage-difference-engine/blob/a6ce72ff7e3901231b1de8f5833b6335d6a3e1cb/site/metal_test.mjs) | Deliberately damage a component and test the resulting behavior. For agent faults, check the affected downstream answer as well as the injected event. |
