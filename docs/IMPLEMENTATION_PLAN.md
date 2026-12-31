# ESP-09 implementation plan

The original goal was independently checkable screening in the existing ESP checkout with Python 3.12+,
the existing Genome, deterministic tasks and a browser client. Preserve user changes. The later instruction
authorizes GitHub main integration. No paid inference or other distribution is included.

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
5. [x] Include evidence, negative findings, slides, a report and commands in the
   local handoff. Track remaining framework requirements in NEXT_ACTIONS.md.

6. [x] Freeze a fresh test of tied predictions. Verify independent seeds and inspect fixed-panel
   diagnostics separately from the full trajectories. See [results](research/TIE_RESULTS.md).
7. [x] Freeze equal-call scheduling at 9dc920d, implement at 0c8607a and independently verify
   targets, splits, charged calls and selected leaders. See [scheduling](research/SCHEDULE_RESULTS.md).
8. [x] Integrate at fd44f02 and verify the hosted offline workflow, Windows setup and container checks.
   Check [Actions](https://github.com/Sivakumarraj/neuro-san-esp/actions) for individual revision status.
9. [x] Add and test saved run history, output isolation, cost frontier and predictor diagnostics.
10. [x] Freeze a size-transfer test at e70bb8a and evaluate six predictors on distinct trees.
11. [x] Recognize all 326 unchanged allocation exports and run the SDK validator on 01300 and 11111.

Review focus: accidental oracle access, stale results, repeated task IDs, duplicate structures and hidden
evaluation costs.
