# Starting point for ESP-09

The working branch research/esp09-submission is an isolated clone of codex/esp-production-readiness at d1cb3347eaf6a141564a929bdb0ece0cdbd96112 (clean). The Downloads checkout research/esp09-audit-recovery at 6dad6bede62fe295184da6a5255b2cf24d76e695 had untracked research/ and scripts/esp09_reproduce.py. Neither original is modified. No AGENTS or continuity documents in either checkout. Commands used were git status -sb, git log, git ls-files, and inspection of the sources below. The starting checkout is not asserted identical to current remote main.

|Capability|Initial finding and next check|
|---|---|
|Genome and search|Partially working. esp/genome/{definition,mutations,seeds}.py validates agent count, references, reachability and cycles. esp/evolve/{loop,pool,headtohead}.py, esp/nsga2.py and scripts/three_way.py implement mutation, search and selection. Confirm that changing delegation changes computed answers.|
|Offline ranking|Verified working on the archived fixture. scripts/offline_search.py with 12 samples and 200 candidates excluded tokens, tied 8 for first and made zero model calls. This does not score the offspring.|
|Three-way pilot|Simulated. esp/eval/rehearsal.py generates hits and token counts from network features and task identity. The reported one-question difference cannot establish superiority. The eight shared starts and four rounds leave little opportunity to change a finalist. Check the initial leader and ties before attributing a miss to ranking.|
|Rejected options|Partially working. Local historical script copied unchanged to research/historical.py. JUDGE[:20] has been inspected across all seeds. Never use it to validate a new design. A fresh prospective rejection audit was missing.|
|Models and recovery|Partially working. esp/surrogate/outcomes.py replaces a gated estimate with a constant. esp/repair and esp/uncertainty.py contain existing policies and reports. A causal improvement from paired interventions is unverified.|
|Transport and task scoring|Partially working. esp/eval/{runner,tasks,accounting}.py, scripts/audit_answers.py and results/verification separate answers from a completed call. Do not infer accuracy from HTTP status. Live held-out claims remain unverified.|
|Interfaces|Partially working. scripts/esp_cli.py demo serves static site/. apps/web/serve.py, byok.py and esp/service/jobs.py have separate server paths. Missing interactive link from rejection to actual alternatives on fresh tasks.|
|Neuro-SAN|Existing evaluator and optimizer configs passed local validation. Actual live model execution is unverified. Existing pyproject requires the SDK. Keep the new offline experiment independent of SDK imports.|
|Build and checks|python -m build produced a wheel and sdist. Ruff passed. The pinned Pillow source installation failed without MSVC. The baseline pytest run was started before changes against the archived tree. See VERIFICATION.md for results. .github/workflows/{ci,experiment}.yml defines checks and opt-in experiments. No hosted CI result is assumed.|

Inventory with the exact tracked paths and entry points is in INVENTORY.md. Experimental claims and setup limitations are tracked separately from proposed work.
