# Tie experiment, frozen before outcome generation

Question: when multiple offspring share the highest forecast, does uniformly sampling among those tied offspring help relative to taking the first one? This is a separate stress test of the search procedure. No change to the previous study or policy thresholds.

- Pair 24 new seeds 801–824. Use the same generator with 24 search, 32 diagnostic and 48 final cases. Verify no task overlap with the original 12 seeds. The data are new jobs in the same distribution.
- Start with the four two-worker stars using Light, Heavy, Balance or Input as the sole helper. Hold Density out of the starting set to create opportunities for search. This deliberately restrictive condition need not reflect a typical deployment.
- Allow 12 new network evaluations in each arm. Use the original six-candidate guided panels, nearest-three predictor, abstention rule and earliest observed leader. Compare first among predicted ties with a uniform draw among predicted ties. Use independent random streams for ties and proposal generation. Preserve original fallback when the predictor abstains. Compare with random unseen trees drawn uniformly without replacement across the full valid space.
- Freeze each finalist on search scores alone. Primary contrast is randomized tie-break minus first on final accuracy, with a descriptive paired 95% seed bootstrap interval. Report wins, ties and losses. Report improvement over starts on search and final scores. Count agent calls separately.
- Secondary diagnostic holds the first-policy trajectory fixed. At each non-abstained tied decision, compare expected accuracy over all tied proposals with the first proposal on audit tasks. Score the incumbent as a reference. Never feed audit results back to search. Count these extra calls.
- As a finite-space check, evaluate all 326 valid trees on the first four seeds' search cases, after the search has ended. This ceiling is not an equal-budget competitor.
- No tuning after final results. Do not generalize to live models, different topology classes or provider savings.
