# ESP-09 implementation plan

Goal: make a screening decision independently checkable in the existing ESP checkout. Use Python 3.12+, the existing Genome, deterministic tasks and a browser client. Preserve user changes. No external model, fee, or publication.

1. [ ] Run python -m research.historical and cross-check its choices with scripts/three_way.py and the original saved traces. Distinguish misses from newly winning networks.
2. [ ] Add tests/test_esp09.py before esp/lab.py. Verify reachability, changed answers, independent grading, strict budgets, recovery bounds and reproducible splits. Run python -m pytest tests/test_esp09.py before and after implementation.
3. [ ] Freeze the experiment in docs/research/EXPERIMENT_PROTOCOL.md. Implement esp/study.py. Verify pool exclusion, cost accounting, rank metrics and replay integrity. Run rejection evaluation before diversity changes and keep final cases sealed until selection.
4. [ ] Serve saved rounds, a network editor and new measured runs via a loopback-only client. Check invalid inputs, errors, offline export, phone and desktop. Verify package and CI checks independently.
5. [ ] Publish no external material. Include evidence, negative findings, slides, a report and commands in the local handoff. Track remaining framework requirements in NEXT_ACTIONS.md.

Review focus: accidental oracle access, stale results, repeated task IDs, duplicate structures and hidden evaluation costs.
