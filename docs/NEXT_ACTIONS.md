# Next actions

The next command from the checkout is `python -m research.check_evidence`.
Then follow [the reproduction guide](research/REPRODUCTION_GUIDE.md).

## Highest-value experiment

The [tie-break stress test](research/TIE_RESULTS.md) has been run. Random search used more
worker invocations than either guided policy. Compare methods at equal invocation budgets on
a new task family. Freeze the new protocol before outcome generation. Never tune on the old
test tasks. Include unseen topology families and keep audit calls separate from the search.

## Remaining engineering and research work

- Rebuild the complete pinned environment on a machine with native Pillow prerequisites.
  Validate the source dependency, Linux and Windows CI, type checks and coverage after installation.
- Quantify transfer across tasks, network sizes and topology families. Compare stronger surrogates,
  evaluate calibration of abstention and audit an affordable random sample of rejections.
- Benchmark a real provider separately if authorized. Preserve original journals with their exact source.
  No API credit or publication is implied by the current work.
- Exercise real evolved networks against hand designs in Neuro-SAN. Validate semantic import and export.
  The deterministic worker tree and echo demonstration do not establish that behavior.
- Extend recovery to learned, correlated failures. The present examples have supplied probabilities.
- The offline lab supports bounded trees, no arbitrary network import or multi-user service.
  The broader generic editor, typed API, full job history, interactive Pareto and uncertainty views,
  concurrency controls and production hardening still require work.

The reviewed research package and full production acceptance are separate milestones.
