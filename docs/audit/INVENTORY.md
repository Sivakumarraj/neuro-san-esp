# Starting inventory at d1cb334

Python modules with a main guard are listed first. Operator commands are also defined in Makefile, the Windows launchers, Docker and .github/workflows. The full tree follows.

## Python entry points

- `apps/optimizer/run_optimizer.py`
- `apps/web/byok.py`
- `apps/web/serve.py`
- `docs/video/music.py`
- `esp/measure.py`
- `esp/report/build.py`
- `esp/report/dossier.py`
- `esp/report/explainer.py`
- `esp/report/guide.py`
- `esp/report/plots.py`
- `esp/report/primer.py`
- `esp/service/attempt_budget.py`
- `scripts/adopt_measurements.py`
- `scripts/all_four_report.py`
- `scripts/audit_answers.py`
- `scripts/autopsy_report.py`
- `scripts/bank_report.py`
- `scripts/baseline_report.py`
- `scripts/budget_replay.py`
- `scripts/budgeted_server.py`
- `scripts/capture_proofs.py`
- `scripts/check_key.py`
- `scripts/cost_report.py`
- `scripts/esp_cli.py`
- `scripts/experiment.py`
- `scripts/experiment_resume.py`
- `scripts/gemini_pairs.py`
- `scripts/headtohead.py`
- `scripts/holdout_report.py`
- `scripts/load_check.py`
- `scripts/local_setup.py`
- `scripts/model_router_report.py`
- `scripts/null_sweep.py`
- `scripts/offline_search.py`
- `scripts/pilot_analysis.py`
- `scripts/pilot_session.py`
- `scripts/pool_benchmark.py`
- `scripts/prescriptor_report.py`
- `scripts/probe_models.py`
- `scripts/reader_holdout.py`
- `scripts/repair_experiment.py`
- `scripts/report_figures.py`
- `scripts/review_study.py`
- `scripts/route_report.py`
- `scripts/run_esp.py`
- `scripts/same_model_report.py`
- `scripts/select_and_judge.py`
- `scripts/selection_ablation.py`
- `scripts/serve_champion.py`
- `scripts/serve_studio.py`
- `scripts/service_report.py`
- `scripts/smoke_inprocess.py`
- `scripts/smoke_live.py`
- `scripts/start_reviewer.py`
- `scripts/surrogate_figures.py`
- `scripts/sync_history.py`
- `scripts/three_way.py`
- `scripts/trace_run.py`
- `scripts/uncertainty_report.py`
- `scripts/verification_report.py`
- `scripts/verify_periodic.py`
- `scripts/verify_reader.py`

## Original tracked paths

```text
.devcontainer/devcontainer.json
.dockerignore
.env.example
.gitattributes
.github/ISSUE_TEMPLATE/bug_report.md
.github/ISSUE_TEMPLATE/config.yml
.github/ISSUE_TEMPLATE/feature_request.md
.github/PULL_REQUEST_TEMPLATE.md
.github/workflows/ci.yml
.github/workflows/experiment.yml
.gitignore
.pymarkdownlint.yaml
CITATION.cff
CODE_OF_CONDUCT.md
CONTRIBUTING.md
Dockerfile
LICENSE
Makefile
README.md
SECURITY.md
SERVING.md
SUPPORT.md
Start-ESP.cmd
Start-Local-ESP.cmd
apps/optimizer/README.md
apps/optimizer/run_optimizer.py
apps/web/byok.html
apps/web/byok.js
apps/web/byok.py
apps/web/local_chat.py
apps/web/local_model.py
apps/web/page.html
apps/web/qwen_chat.py
apps/web/reader.hocon
apps/web/replay.html
apps/web/serve.py
compose.yaml
constraints.txt
deploy/huggingface/Dockerfile
deploy/huggingface/README.md
docs/ALL-FOUR.md
docs/ANSWER-AUDIT.md
docs/DESIGN.md
docs/ESP-System-Design.docx
docs/ESP-System-Design.pdf
docs/FAILURE-DIRECTED-EVOLUTION.md
docs/FINDINGS.md
docs/GEMINI-PILOT.md
docs/GUIDE.md
docs/LOCAL-VERIFICATION.md
docs/MODEL-ROUTER.md
docs/PRESCRIPTOR.md
docs/RELEASE-2026-12-16.md
docs/RELEASE-CRITERIA.md
docs/REPORT.md
docs/RESULTS.md
docs/REVIEWER.md
docs/SAME-MODEL.md
docs/SUBMISSION.md
docs/THREE-WAY.md
docs/answer-audit.json
docs/neuro-san-esp-Beginner-Guide.pdf
docs/neuro-san-esp-Dossier.pdf
docs/neuro-san-esp-Explainer.pdf
docs/neuro-san-esp-Paid-Runs.pdf
docs/neuro-san-esp-Primer.pdf
docs/neuro-san-esp-Verification.pdf
docs/pilot-reconciled.json
docs/pilot-simulation.json
docs/proofs/2026-12-13.md
docs/proofs/accelerator.txt
docs/proofs/index.json
docs/proofs/lint.txt
docs/proofs/log.txt
docs/proofs/offline_search.txt
docs/proofs/periodic_server.txt
docs/proofs/serving_champion.txt
docs/proofs/studio.txt
docs/proofs/tests.txt
docs/proofs/tree.txt
docs/screenshots/01-web-client.png
docs/screenshots/02-question-typed.png
docs/screenshots/03-agent-session.png
docs/screenshots/fresh-clone-chrome.png
docs/screenshots/web-01-loaded.png
docs/screenshots/web-02-answered.png
docs/superpowers/plans/2026-12-20-reviewer.md
docs/video/.gitignore
docs/video/README.md
docs/video/film.html
docs/video/music.py
docs/video/package-lock.json
docs/video/package.json
docs/video/render.js
esp/__init__.py
esp/all_four.py
esp/autopsy.py
esp/config.py
esp/eval/__init__.py
esp/eval/accounting.py
esp/eval/bank.py
esp/eval/calculator_tool.py
esp/eval/corpus_tool.py
esp/eval/counterfactual.py
esp/eval/failover.py
esp/eval/fresh.py
esp/eval/holdout.py
esp/eval/judge_plus.py
esp/eval/measurements.py
esp/eval/networks/smoke.hocon
esp/eval/penalty_tool.py
esp/eval/pricing.py
esp/eval/ratelimit.py
esp/eval/rehearsal.py
esp/eval/review.py
esp/eval/runner.py
esp/eval/stats.py
esp/eval/suites.py
esp/eval/tasks.py
esp/eval/world.py
esp/evolve/__init__.py
esp/evolve/context.py
esp/evolve/experiment.py
esp/evolve/headtohead.py
esp/evolve/loop.py
esp/evolve/paid.py
esp/evolve/pool.py
esp/genome/__init__.py
esp/genome/definition.py
esp/genome/mutations.py
esp/genome/prune.py
esp/genome/seeds.py
esp/measure.py
esp/model_router.py
esp/nsga2.py
esp/prescription.py
esp/prescriptor.py
esp/repair/__init__.py
esp/repair/archive.py
esp/repair/policy.py
esp/repair/replay.py
esp/repair/search.py
esp/report/__init__.py
esp/report/build.py
esp/report/dossier.py
esp/report/explainer.py
esp/report/facts.py
esp/report/guide.py
esp/report/layout.py
esp/report/plots.py
esp/report/primer.py
esp/route.py
esp/same_model.py
esp/service/__init__.py
esp/service/attempt_budget.py
esp/service/coded_tools.py
esp/service/file_lock.py
esp/service/jobs.py
esp/service/measure_tools.py
esp/service/optimizer.py
esp/service/preflight.py
esp/service/state.py
esp/serving.py
esp/surrogate/__init__.py
esp/surrogate/outcomes.py
esp/surrogate/per_question.py
esp/surrogate/predictor.py
esp/trace.py
esp/uncertainty.py
output/pdf/ESP-Interim-Evidence.pdf
pyproject.toml
registries/evaluator.hocon
registries/manifest.hocon
registries/optimizer.hocon
requirements.lock
results/all-four/fresh-2026-11/c3.jsonl
results/all-four/fresh-2026-11/designer.jsonl
results/all-four/judge-2026-11/c3.jsonl
results/all-four/judge-2026-11/designer.jsonl
results/all-four/select-2026-11/c1.jsonl
results/all-four/select-2026-11/c2.jsonl
results/all-four/select-2026-11/c3.jsonl
results/all-four/select-2026-11/designer.jsonl
results/all-four/summary.json
results/autopsy/summary.json
results/calibration/designer_select20.json
results/figures/fitness.png
results/figures/pareto.png
results/figures/report-by-kind.png
results/figures/report-frontier.png
results/figures/report-headline.png
results/figures/report-replication.png
results/figures/surrogate.png
results/headtohead/paid-2026-10/0-check/runs.jsonl
results/headtohead/paid-2026-10/1-gemini-champion/runs.jsonl
results/headtohead/paid-2026-10/2-select-gemini-networks/designer.jsonl
results/headtohead/paid-2026-10/2-select-gemini-networks/flat.jsonl
results/headtohead/paid-2026-10/2-select-gemini-networks/mergeA.jsonl
results/headtohead/paid-2026-10/2-select-gemini-networks/mergeB.jsonl
results/headtohead/paid-2026-10/2-select-gemini-networks/pair.jsonl
results/headtohead/paid-2026-10/2-select-gemini-networks/searchcoord.jsonl
results/headtohead/paid-2026-10/2-select-gemini-networks/solo.jsonl
results/headtohead/paid-2026-10/3-judge-flat/repeat1/designer.jsonl
results/headtohead/paid-2026-10/3-judge-flat/repeat1/flat.jsonl
results/headtohead/paid-2026-10/3-judge-flat/repeat2/designer.jsonl
results/headtohead/paid-2026-10/3-judge-flat/repeat2/flat.jsonl
results/headtohead/paid-2026-10/4-select-children-of-flat/m_0a81cde717382f81.jsonl
results/headtohead/paid-2026-10/4-select-children-of-flat/m_1901ab621221ed9c.jsonl
results/headtohead/paid-2026-10/4-select-children-of-flat/m_2962f3e47a9a00a2.jsonl
results/headtohead/paid-2026-10/4-select-children-of-flat/m_2cc4231b7d3fb81d.jsonl
results/headtohead/paid-2026-10/4-select-children-of-flat/m_ae75f0b5e95f827f.jsonl
results/headtohead/paid-2026-10/4-select-children-of-flat/m_b60ab3825ff40f34.jsonl
results/headtohead/paid-2026-10/4-select-children-of-flat/m_f4bd036e7ed1602b.jsonl
results/headtohead/paid-2026-10/4-select-children-of-flat/m_f8134cc80a0a8689.jsonl
results/headtohead/paid-2026-10/5-judge-2cc4/repeat1/designer.jsonl
results/headtohead/paid-2026-10/5-judge-2cc4/repeat1/evolved.jsonl
results/headtohead/paid-2026-10/5-judge-2cc4/repeat2/designer.jsonl
results/headtohead/paid-2026-10/5-judge-2cc4/repeat2/evolved.jsonl
results/headtohead/paid-2026-10/6-judge-plus-P001-P100/designer.jsonl
results/headtohead/paid-2026-10/6-judge-plus-P001-P100/evolved.jsonl
results/headtohead/paid-2026-10/7-select-search10/2cc4-mini.jsonl
results/headtohead/paid-2026-10/7-select-search10/2cc4.jsonl
results/headtohead/paid-2026-10/7-select-search10/designer.jsonl
results/headtohead/paid-2026-10/7-select-search10/flat.jsonl
results/headtohead/paid-2026-10/8-judge-search10/designer.jsonl
results/headtohead/paid-2026-10/8-judge-search10/evolved.jsonl
results/headtohead/paid-2026-10/summary.json
results/heldout_bank/designer.json
results/heldout_bank/evolved.json
results/history.json
results/live/2026-09-29/run1-6859dda-J001-J020.json
results/live/2026-09-29/run1-designer-J001-J020.json
results/live/2026-09-29/run2-J021-J040.jsonl
results/meridian-review/gemini-2026-11-30.json
results/prescriptor/summary.json
results/rehearsal/compare.json
results/rehearsal/totals.json
results/replication/fresh-2026-10/1-fresh/designer-promoted.jsonl
results/replication/fresh-2026-10/1-fresh/designer.jsonl
results/replication/fresh-2026-10/1-fresh/evolved.jsonl
results/replication/fresh-2026-10/summary.json
results/router/judge-2026-11/2cc4-mini.jsonl
results/router/summary.json
results/routing/summary.json
results/structure/fresh-nano-2026-11/2cc4-nano.jsonl
results/structure/fresh-nano-2026-11/designer.jsonl
results/structure/fresh-nano-2026-11/evolved.jsonl
results/structure/judge-nano-2026-11/2cc4-nano.jsonl
results/structure/judge-nano-2026-11/designer.jsonl
results/structure/summary.json
results/uncertainty/summary.json
results/verification/2026-12-13-reader.json
results/verification/2026-12-13.json
results/verification/2026-12-15-linked.json
results/verification/2026-12-20/genome.json
results/verification/2026-12-20/pair.json
results/verification/2026-12-20/parent.json
results/verification/2026-12-20/reader.json
results/verification/2026-12-20/replay.json
results/verification/2026-12-20/search.json
results/verification/2026-12-20/study.json
results/verification/holdout/gemini-pairs-2026-12-16.json
results/verification/holdout/reader-fresh.json
scripts/adopt_measurements.py
scripts/all_four_report.py
scripts/audit_answers.py
scripts/autopsy_report.py
scripts/bank_report.py
scripts/baseline_report.py
scripts/budget_replay.py
scripts/budgeted_server.py
scripts/capture_proofs.py
scripts/check_key.py
scripts/cost_report.py
scripts/esp_cli.py
scripts/experiment.py
scripts/experiment_resume.py
scripts/gemini_pairs.py
scripts/headtohead.py
scripts/holdout_report.py
scripts/load_check.py
scripts/local_setup.py
scripts/model_router_report.py
scripts/null_sweep.py
scripts/offline_search.py
scripts/pilot_analysis.py
scripts/pilot_session.py
scripts/pilot_stats.py
scripts/pool_benchmark.py
scripts/prescriptor_report.py
scripts/probe_models.py
scripts/reader_holdout.py
scripts/repair_experiment.py
scripts/report_figures.py
scripts/review_study.py
scripts/route_report.py
scripts/run_esp.py
scripts/same_model_report.py
scripts/select_and_judge.py
scripts/selection_ablation.py
scripts/serve_champion.py
scripts/serve_studio.py
scripts/service_report.py
scripts/smoke_inprocess.py
scripts/smoke_live.py
scripts/start_reviewer.py
scripts/studio_local.py
scripts/surrogate_figures.py
scripts/sync_history.py
scripts/three_way.py
scripts/trace_run.py
scripts/uncertainty_report.py
scripts/verification_report.py
scripts/verify_periodic.py
scripts/verify_reader.py
site/demo.js
site/index.html
site/record.js
site/style.css
state/champion.json
tasks/meridian_bank.jsonl
tests/__init__.py
tests/conftest.py
tests/fixtures/cache/2a8d17827e88b3ed.json
tests/fixtures/cache/39fd57c6e575c298.json
tests/fixtures/cache/3bf9c008d880c3fc.json
tests/fixtures/cache/459ac1a66d925b0c.json
tests/fixtures/cache/4c20dbbed359ab7a.json
tests/fixtures/cache/59b12db4896e63d8.json
tests/fixtures/cache/6859dda0dfabcf2d.json
tests/fixtures/cache/bb3340f7f3c91f05.json
tests/fixtures/cache/c3ee2e0c4a6156c5.json
tests/fixtures/cache/cbe128a617466fe9.json
tests/fixtures/cache/cd06778520823bc3.json
tests/fixtures/cache/deca12e87a49c1c5.json
tests/test_ablation_baseline.py
tests/test_accounting.py
tests/test_all_four.py
tests/test_answer_audit.py
tests/test_attempt_budget.py
tests/test_autopsy.py
tests/test_bank.py
tests/test_bank_report.py
tests/test_budget_replay.py
tests/test_calculator_tool.py
tests/test_calibration.py
tests/test_check_key.py
tests/test_coded_tools.py
tests/test_committed_measurements.py
tests/test_config_env.py
tests/test_container.py
tests/test_context.py
tests/test_devcontainer.py
tests/test_docs.py
tests/test_empty_balance.py
tests/test_eval_and_surrogate.py
tests/test_experiment.py
tests/test_experiment_resume.py
tests/test_failover.py
tests/test_file_lock.py
tests/test_fresh.py
tests/test_genome.py
tests/test_grade.py
tests/test_ground_truth.py
tests/test_guide.py
tests/test_hardening.py
tests/test_headtohead.py
tests/test_hocon_contract.py
tests/test_holdout.py
tests/test_judge_plus.py
tests/test_lease_and_clock.py
tests/test_live_quota_payloads.py
tests/test_local_model.py
tests/test_measure.py
tests/test_measure_tools.py
tests/test_model_config.py
tests/test_model_router.py
tests/test_mutations.py
tests/test_nsga2.py
tests/test_offline_search.py
tests/test_optimizer_safety.py
tests/test_outcome_surrogate.py
tests/test_packaging.py
tests/test_paid.py
tests/test_paid_entrypoints.py
tests/test_pareto_selection.py
tests/test_penalty_tool.py
tests/test_per_question.py
tests/test_pilot_session.py
tests/test_pool.py
tests/test_preflight.py
tests/test_prescription.py
tests/test_prescriptor.py
tests/test_pricing.py
tests/test_proofs.py
tests/test_provider_switch.py
tests/test_providers.py
tests/test_ratelimit.py
tests/test_ratelimit_keyring.py
tests/test_ratelimit_max_retries.py
tests/test_recovery_integrity.py
tests/test_release_offline.py
tests/test_repair.py
tests/test_repair_budget.py
tests/test_repair_report.py
tests/test_replication.py
tests/test_report.py
tests/test_report_doc.py
tests/test_report_facts.py
tests/test_review_distribution.py
tests/test_review_study.py
tests/test_reviewer_keys.py
tests/test_route.py
tests/test_same_model.py
tests/test_select_and_judge.py
tests/test_service.py
tests/test_service_report.py
tests/test_service_surrogate.py
tests/test_serving.py
tests/test_smoke_live.py
tests/test_studio.py
tests/test_studio_local.py
tests/test_suites.py
tests/test_task_outcomes.py
tests/test_three_way.py
tests/test_trace.py
tests/test_training.py
tests/test_uncertainty.py
tests/test_verify_periodic.py
tests/test_web.py
tests/test_zero_token_cache.py
```
