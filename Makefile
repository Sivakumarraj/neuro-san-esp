.PHONY: replicate same-model same-model-run model-router all-four prescriptor install test lint lint-docs check validate hocon offline-check bank bank-report cost-report pool headtohead experiment guide check-key smoke measure figures ablation probe baseline search holdout route uncertainty autopsy trace offline null-sweep report proofs dossier primer explainer verify service-report champion studio docker clean

# Only the literal command-line opt-in authorizes a paid plan.
override PAID_FLAG :=
ifeq ($(origin GO),command line)
ifeq ($(GO),1)
override PAID_FLAG := --go
endif
endif

install:
	pip install -e ".[dev]"

test:
	python -m pytest tests -q

lint:
	ruff check esp tests scripts apps

# The docs, with the markdown linter and settings neuro-san-studio gates on.
lint-docs:
	pymarkdown --config .pymarkdownlint.yaml scan *.md docs/*.md

# The gate. Run it before every commit; nothing is merged that fails it. No key,
# no network, no budget: lint, the docs, every registry through neuro-san's own
# validator, the whole suite, and a real offline search over the committed
# measurements. CI runs the same checks on every push; running them here first
# means a push is never the first time they run.
validate: lint lint-docs hocon test offline-check

# Kept so older instructions still work.
check: validate

# neuro-san's own validator over every served registry. The contract tests in
# tests/test_hocon_contract.py cover what the validator cannot know.
hocon:
	@for f in registries/optimizer.hocon registries/evaluator.hocon; do \
	  AGENT_TOOL_PATH=$$PWD PYTHONPATH=$$PWD python -m neuro_san.client.hocon_validator_cli $$f \
	    || exit 1; \
	done

# Phase B and C over the committed measurements, small enough to run on every
# validate. A step that can genuinely fail: it trains on real data.
offline-check:
	PYTHONPATH=$$PWD python scripts/offline_search.py --cache tests/fixtures/cache --pool 200

# Does the configured provider accept the key? One free call -- listing models
# costs nothing -- asked before anything long or public starts.
check-key:
	PYTHONPATH=$$PWD python scripts/check_key.py

# The whole path on your key: preflight, then the four showcase questions put
# to the champion as the web page serves it. Real calls, real cost -- a few
# dozen model calls in all. Everything else here is offline by design.
smoke:
	PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD python scripts/smoke_live.py

# Measure any neuro-san network on any question file -- the capability neuro-san
# lacks. Real calls. NETWORK is a HOCON path or a manifest name; TASKS is a JSON
# Lines file of {"question", "answer"} (default: the built-in 17 questions).
#   make measure NETWORK=registries/my_network.hocon TASKS=my_questions.jsonl
measure:
	PYTHONPATH=$$PWD AGENT_TOOL_PATH=$${AGENT_TOOL_PATH:-$$PWD} python -m esp.measure $(NETWORK) --tasks $${TASKS:-meridian}

# The 250-question held-out bank, written out as a question file anyone can
# read, paste into the web page, or hand to `make measure TASKS=...`. Generated,
# so this only needs re-running when esp/eval/bank.py changes; a test fails if
# the committed file drifts from the generator.
bank:
	PYTHONPATH=$$PWD python -c "from esp.eval.bank import BANK, to_jsonl; open('tasks/meridian_bank.jsonl', 'w').write(to_jsonl(BANK))"

# The held-out bank measurements, from the committed reports: each network beside
# what it scored on the seventeen it was selected on, by depth, and paired.
bank-report:
	PYTHONPATH=$$PWD python scripts/bank_report.py

# Every committed network in tokens and in dollars. Tokens are a fair price only
# while every agent runs the same model; the search's best move breaks that.
cost-report:
	PYTHONPATH=$$PWD python scripts/cost_report.py

# The pool benchmark: measure a pool of networks once, then compare search
# strategies over it in hundreds of replicate searches for free. Plan and price
# only unless told: REHEARSE=1 runs everything against a simulated provider for
# $0; GO=1 spends. Resumes from the cache if stopped.
pool:
	PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD python scripts/pool_benchmark.py $(PAID_FLAG) $(if $(REHEARSE),--rehearse --replicates 100,)

# The designer against the champion with its copy removed, on unseen judge
# questions, repeated, with an estimated stopping threshold. Plan only unless GO=1 (paid) or
# REHEARSE=1 (simulated, $0). Resumes from its log if stopped.
headtohead:
	PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD python scripts/headtohead.py $(PAID_FLAG) $(if $(REHEARSE),--rehearse,) $(if $(BUDGET),--budget $(BUDGET),)

# The same-budget experiment: a Predictor-guided search against a random-choice
# one, each selecting on meridian-select and judged on meridian-judge. Prints the
# plan and its price and stops; GO=1 spends. Resumes from the cache if stopped.
experiment:
	PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD python scripts/experiment.py $(PAID_FLAG)

# Every published figure about the Predictor, regenerated from committed data.
figures:
	PYTHONPATH=$$PWD python scripts/surrogate_figures.py

# Does the Predictor pick better networks than chance? Every way of holding out
# three of the committed measurements, trained on the rest exactly as a wake
# is. About 45 CPU-minutes, spread over every core; no key, no calls.
ablation:
	PYTHONPATH=$$PWD python scripts/selection_ablation.py

# Google's free tier only: which Gemini models answer today, and what each one's
# daily cap is. A search that starts on an exhausted model scores every
# candidate zero. Paid providers have no daily cap, so there is nothing to probe.
probe:
	PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD python scripts/probe_models.py

# Measure the seed topologies only, on the configured provider. Three
# candidates, roughly 500 model calls.
baseline:
	PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD python scripts/run_esp.py --seeds-only --out results

# The full loop: measure, train, search free, pay for the elite.
search:
	PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD python scripts/run_esp.py --generations 3 --elite 3 --out results

# The replication the headline needs: on the forty fresh questions no network
# has been asked (esp/eval/fresh.py), twice each, at 10 documents a search, the
# designer's shape, 2cc4 with its Researcher promoted, and the designer's shape
# with every specialist promoted -- the control that separates structure from
# model. Plans and prices only; GO=1 spends, each network with an estimated threshold
# (about $0.70 in all at the headline's prices). Resumes from its logs.
#
# The models are pinned to the ones the committed runs used. With only an
# OpenAI key set, the provider's default ladder is gpt-5.4-mini and gpt-5.5,
# which built networks no committed run measured, under the committed labels.
MEASURED_MODELS = ESP_PROVIDER=openai ESP_DEFAULT_MODEL=gpt-5.4-nano \
	ESP_MODEL_TIERS=gpt-5.4-nano,gpt-5.4-mini
REPLICATE_OUT ?= results/replication/fresh-2026-10/1-fresh
replicate:
	@export $(MEASURED_MODELS) ESP_SEARCH_RESULTS=10 ESP_PIN_MODELS=1 PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD; \
	run() { python scripts/select_and_judge.py measure "$$@" --suite fresh --repeats 2 \
	          --out $(REPLICATE_OUT) $(PAID_FLAG); }; \
	run designer --budget 0.25 & a=$$!; \
	run 2cc4 --label evolved --promote Researcher --budget 0.35 & b=$$!; \
	run designer --label designer-promoted --promote ContractSpecialist \
	    --promote DepotSpecialist --promote IncidentSpecialist --budget 0.45 & c=$$!; \
	status=0; for pid in $$a $$b $$c; do wait $$pid || status=1; done; \
	if [ -n "$(PAID_FLAG)" ]; then python scripts/select_and_judge.py summary $$(dirname $(REPLICATE_OUT)) \
	    --pair designer evolved --pair designer-promoted evolved \
	    > $$(dirname $(REPLICATE_OUT))/summary.json && cat $$(dirname $(REPLICATE_OUT))/summary.json; fi; \
	exit $$status

# The same-model test fixed in docs/SAME-MODEL.md before it ran: 2cc4 against
# the designer's shape with every agent of both on gpt-5.4-nano, so any gain is
# the network's own. Reads the committed logs in results/structure/; costs
# nothing. DIR=<folder holding judge/ or fresh/> reads your own run instead.
same-model:
	PYTHONPATH=$$PWD python scripts/same_model_report.py $(if $(DIR),--dir $(DIR),)

# The run behind it, on the settings it was measured with: plans and prices
# only; GO=1 spends, each network with a $0.40 estimate. SUITE=fresh asks the 40
# fresh questions. Writes to runs/same-model/ and resumes from its logs.
SUITE ?= judge
same-model-run:
	@export $(MEASURED_MODELS) ESP_SEARCH_RESULTS=10 ESP_PIN_MODELS=1 PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD; \
	out=runs/same-model/$(SUITE); \
	run() { python scripts/select_and_judge.py measure "$$@" --suite $(SUITE) --repeats 2 \
	          --out $$out --budget 0.40 $(PAID_FLAG); }; \
	run designer & a=$$!; run 2cc4 --label 2cc4-nano & b=$$!; \
	status=0; for pid in $$a $$b; do wait $$pid || status=1; done; exit $$status

# The second test, docs/MODEL-ROUTER.md: 2cc4 with the Researcher's model chosen
# per question, nano or mini, under the designer's cost. Fitted on select, judged
# on judge and fresh from the committed logs; costs nothing.
model-router:
	PYTHONPATH=$$PWD python scripts/model_router_report.py

# The third test, docs/ALL-FOUR.md: three candidates screened on select beside
# the designer's shape, the winner judged on judge and fresh against the same
# five pass marks. Reads the committed logs in results/all-four/; costs nothing.
all-four:
	PYTHONPATH=$$PWD python scripts/all_four_report.py

# The fourth test, docs/PRESCRIPTOR.md: ESP with both of its models. A neural
# Prescriptor is evolved against the Predictor to choose which of four measured
# networks answers each question, and is held against prescribing one network
# for all of them. Reads the committed logs; costs nothing.
prescriptor:
	PYTHONPATH=$$PWD python scripts/prescriptor_report.py

# Select a winner on half the tasks, then judge it on the half it was not
# selected on. Costs nothing: every evaluation recorded the outcome of each
# individual task, so the question is already answerable from what is committed.
holdout:
	PYTHONPATH=$$PWD python scripts/holdout_report.py

# Route each question to the cheap or the strong network: fitted and tuned on the
# select runs, judged once on the judge runs. Costs nothing; reads the committed
# logs in results/headtohead/paid-2026-10/.
route:
	PYTHONPATH=$$PWD python scripts/route_report.py

# Is the network sure? Whether its two runs of each question agree, as a gate
# in front of the strong network and as a flag on its own answers. Beliefs are
# fitted on judge and checked on fresh. Costs nothing; reads the committed logs.
uncertainty:
	PYTHONPATH=$$PWD python scripts/uncertainty_report.py

# Why the networks miss the multi-incident penalty questions, most of both
# networks' wrong answers: every wrong number checked against the world's own
# hours and rates. Costs nothing; reads the committed logs.
autopsy:
	PYTHONPATH=$$PWD python scripts/autopsy_report.py

# Inside a run: every agent's own tokens and dollars, and what each passed up,
# for the penalty questions on both networks of the uncertainty study. Plan only
# unless GO=1, about $0.07 at stage 8's prices; REPORT=1 reads results/trace/.
trace:
	PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD python scripts/trace_run.py $(PAID_FLAG) $(if $(REPORT),--report,)

# Phase B and C only: train the Predictor on whatever real evaluations are
# cached, then evolve against it. Zero provider calls, so this runs with no
# budget and no key at all.
offline:
	PYTHONPATH=$$PWD python scripts/offline_search.py --cache tests/fixtures/cache --pool 2000

# Is the gate's verdict stable, or an artifact of one fold seed? Sweeps seeds
# and shuffle counts over the committed measurements. Costs nothing, and exists
# because two different nulls for one objective were once documented at once.
null-sweep:
	PYTHONPATH=$$PWD python scripts/null_sweep.py

# Start a real neuro-san server and prove it fires the optimiser by itself.
# The one claim in this repository a unit test cannot check: that an
# invocation:"event" agent on a cron schedule is started by the framework with
# no user and no client attached. Cron is shortened to once a minute for the
# duration; a verification that takes an hour is one nobody runs.
verify:
	PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD python scripts/verify_periodic.py

# Run the commands whose output appears in the dossier, and record it. The
# transcripts in the PDF are captured, never typed -- a claim that cannot drift
# away from what the repository actually does.
proofs:
	PYTHONPATH=$$PWD AGENT_TOOL_PATH=$$PWD python scripts/capture_proofs.py

# The same project for a reader who knows nothing at all -- not agents, not
# models, not tokens. Every idea anchored to something ordinary: a restaurant
# kitchen, a wind tunnel, an electricity bill. Makes the same admissions as
# every other document here, because the reader least able to check is the one
# who most deserves them.
explainer:
	PYTHONPATH=$$PWD python -m esp.report.explainer

# The same project explained to somebody who has never seen it: no neuro-san,
# no evolutionary computation, no jargon. Makes the same admissions as the
# dossier -- a beginner's version that drops the parts that did not work is not
# a simpler document, it is a less true one.
primer:
	PYTHONPATH=$$PWD python -m esp.report.primer

# How the repository runs, for a beginner: every word, the exam, how a team
# answers and is scored, every command with real output. Built from the code and
# committed data, so its examples cannot drift from the project.
guide:
	PYTHONPATH=$$PWD python -m esp.report.guide

# The whole project as one PDF: the gap it fills, every file, the service, the
# captured proofs, and the run report carried in full.
dossier: proofs
	PYTHONPATH=$$PWD python -m esp.report.dossier
	PYTHONPATH=$$PWD python -m esp.report.primer

# Serve the best-measured topology so a person can talk to it. Until this
# existed, the winner of the search was a hash in a report -- one step short of
# the point, which is that one of these topologies is better to actually use.
champion:
	PYTHONPATH=$$PWD python scripts/serve_champion.py --state $${ESP_STATE:-state}

# Every measured network at once, in neuro-san's own accelerator UI, so the
# same question can be put to the designer's shape and to the network that beat
# it. The UI lands on 4173 and talks to a neuro-san server on 8080; nsflow
# starts both.
studio:
	PYTHONPATH=$$PWD python scripts/serve_studio.py $(STUDIO_ARGS)
	@# Checked before it is used, because the failure is otherwise a bare
	@# ModuleNotFoundError from inside a make recipe, which says nothing about
	@# what to install.
	@python -c "import nsflow" 2>/dev/null || { \
	  echo ""; \
	  echo "make studio needs nsflow, neuro-san's accelerator UI, and it is not"; \
	  echo "installed. It is an extra because it is a large install:"; \
	  echo ""; \
	  echo "    pip install -e \".[studio]\"      # or .[dev], which includes it"; \
	  echo ""; \
	  exit 1; \
	}
	@# The key, before the UI rather than after. Without this the first failure
	@# is an agent replying "API key not valid" in the chat panel, which is a bad
	@# place to find out and a worse one in front of somebody. Non-fatal: twelve
	@# topologies are worth looking at even with no key, so it warns and opens.
	@PYTHONPATH=$$PWD python scripts/check_key.py --warn --quiet-when-fine
	@# `python -m nsflow.run`, not the `nsflow` console script: the script
	@# installed by nsflow 0.6.19 imports a `main` its own run module does not
	@# define, so it fails on import. The module runs fine, and 0.7 fixes the
	@# script -- the module form works on both.
	@#
	@# Use the same dotenv loader as the ESP entry points before nsflow spawns
	@# its child processes. Treat .env as configuration data, never shell code.
	AGENT_MANIFEST_FILE=$$PWD/registries/studio_manifest.hocon \
	AGENT_TOOL_PATH=$$PWD PYTHONPATH=$$PWD \
	python -c 'import runpy; from esp.config import bootstrap; bootstrap(); runpy.run_module("nsflow.run", run_name="__main__", alter_sys=True)'

# Turn the service's accumulated population into the report inputs. Without
# this the service is invisible: history.json is written by the batch run, and
# an optimiser could accumulate for weeks while the report still showed the last
# afternoon the batch script finished.
service-report:
	PYTHONPATH=$$PWD python scripts/service_report.py --state $${ESP_STATE:-state} --out results
	PYTHONPATH=$$PWD python -m esp.report.plots
	PYTHONPATH=$$PWD python -c "from esp.report.build import Report; print(Report('results').build())"

report:
	PYTHONPATH=$$PWD python scripts/baseline_report.py results
	PYTHONPATH=$$PWD python -m esp.report.plots
	PYTHONPATH=$$PWD python -c "from esp.report.build import Report; print(Report('results').build())"

docker:
	docker build -t neuro-san-esp .
	docker run --rm neuro-san-esp

clean:
	rm -rf .pytest_cache .ruff_cache **/__pycache__ *.egg-info .esp-networks

# Output repairs over archived replies only. These targets never call a provider.
.PHONY: diagnose repair counterfactual repair-benchmark repair-report
diagnose: autopsy

repair:
	python scripts/repair_experiment.py repair

counterfactual:
	python scripts/repair_experiment.py counterfactual

repair-benchmark:
	python scripts/repair_experiment.py benchmark

repair-report:
	python scripts/repair_experiment.py report
