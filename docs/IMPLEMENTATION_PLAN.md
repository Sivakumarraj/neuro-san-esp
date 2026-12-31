# ESP-09 implementation plan

Goal: make a screening decision independently checkable in the existing ESP checkout. Use Python 3.12+, the
existing Genome, deterministic tasks and a browser client. Preserve user changes. No external model, fee, or
publication.

1. [x] Run python -m research.historical and cross-check its choices with scripts/three_way.py and the
   original saved traces. Distinguish misses from newly winning networks.
2. [x] Add tests/test_esp09.py before esp/lab.py. Verify reachability, changed answers, independent grading,
   strict budgets, recovery bounds and reproducible splits. Run python -m pytest tests/test_esp09.py before
   and after implementation.
3. [x] Freeze the experiment in docs/research/EXPERIMENT_PROTOCOL.md. Implement esp/study.py. Verify pool
   exclusion, cost accounting, rank metrics and replay integrity. Run rejection evaluation before diversity
   changes and keep final cases sealed until selection.
4. [x] Serve saved rounds, a network editor and new measured runs via a loopback-only client. Check invalid
   inputs, errors, offline export, phone and desktop. Check wheel replay and local CI commands. Hosted
   execution is tracked separately in VERIFICATION.md.
5. [x] Publish no external material. Include evidence, negative findings, slides, a report and commands in the
   local handoff. Track remaining framework requirements in NEXT_ACTIONS.md.

6. [x] Freeze a fresh test of tied predictions. Verify independent seeds and inspect fixed-panel
   diagnostics separately from the full trajectories. See [results](research/TIE_RESULTS.md).
7. [x] Freeze equal-call scheduling at 9dc920d, implement at 0c8607a and independently verify
   targets, splits, charged calls and selected leaders. See [scheduling](research/SCHEDULE_RESULTS.md).
8. [ ] Integrate into GitHub main under the subsequent authorization and verify hosted checks.
9. [x] Add and test saved run history, output isolation, cost frontier and predictor diagnostics.
10. [x] Freeze a size-transfer test at e70bb8a and evaluate six predictors on distinct trees.

Review focus: accidental oracle access, stale results, repeated task IDs, duplicate structures and hidden
evaluation costs.
