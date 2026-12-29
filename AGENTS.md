# ESP-09 continuity

Read docs/PROJECT_STATE.md, docs/IMPLEMENTATION_PLAN.md, docs/PROGRESS.md,
docs/VERIFICATION.md and docs/NEXT_ACTIONS.md. Keep existing work and local journals intact.

Run scripts offline with ESP_NO_DOTENV=1. Never include .env or private checkpoints in exports.
Use a new output folder for each independent replay. Preserve negative results and freeze new
test tasks before changing any policy. Keep reference reports separate from regenerated data.

Start with python -m research.check_evidence. For the full suite, use the project Python environment
in a Git checkout. No paid calls, publication or pushes without explicit approval.
