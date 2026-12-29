---
title: neuro-san-esp — measured agent network
emoji: 🧬
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
license: apache-2.0
---

## Reviewing a measured agent network

The image starts in replay mode. It presents the historical comparison and
recorded answers without an API key. The live configuration described below is
optional and should be restricted to authorized users.

The replay compares the recorded C3 and Designer runs. C3 answered 187 of
200 trials correctly. Designer answered 151 of its 188 recorded trials
correctly, with 12 second attempts missing. C3 changed the topology, model
assignment and calculator access together. On the fresh set, C3 scored 71/80
against 60/80. That accuracy difference was inconclusive.

The [source project](https://github.com/Sivakumarraj/neuro-san-esp) includes
the measurements and scripts. In replay mode, `GET /health` should report
`replay`, and `POST /ask` and `POST /api/measure` should return 404.
The 13 December checks ran locally. Verify the container separately.

## Optional live service

Bind a single worker to persistent private storage before accepting paid
requests. Set `ESP_STATE` to the mounted directory and protect the daily
counter file too. Interrupted measurements retain completed network reports
and stop on restart. Report links are private. In normal live mode check
`GET /ready` after startup. Reviewer-key mode does not offer measurement history.

Ask it about **Meridian Logistics** — a company that does not exist. 24 depots, 40 contracts,
124 documents, all invented for the benchmark. Its questions exercise document retrieval
and multi-step reasoning. The accuracy of a configured network can depend on topology,
prompts, model choice and tool access.

In live mode the playground checks recognized benchmark questions against recorded answers.

## Deploying your own

1. Create a Space → **Docker** → blank.
2. Use the repository root as the build context. Verify the web image locally with
   `docker build -f deploy/huggingface/Dockerfile -t esp-replay .` from that root.
   In a clean export of the tracked checkout, replace the root Dockerfile and README
   with this directory's copies before uploading the export. The original root Dockerfile
   runs a one-shot offline search. Never include private state or credentials.
3. Open the Space and verify the recorded comparison loads. No key is needed in replay mode.
4. To enable live mode, set `ESP_WEB_REPLAY_ONLY=0` and configure `ESP_WEB_TOKEN`
   as a secret before adding the provider key. `OPENAI_API_KEY`
   serves `2cc4` on the models it was judged on. With `ANTHROPIC_API_KEY` or `GOOGLE_API_KEY`
   its models move rung for rung, and the page says that score was not measured there.
   Never put the key in the Dockerfile or the repo — it is baked into every layer if you do.
5. Optional: `ESP_WEB_MAX_QUESTIONS` (default 40) caps how many questions the Space answers per
   UTC day, and `ESP_WEB_PER_CLIENT_HOURLY` (default 10) caps each visitor's share per hour.
   Every answer is several paid model calls, and one careless loop spends the day.
6. Run live mode with one replica using the image's default entry point. The server uses a
   single worker because quotas and running job state are process-local. Horizontal scaling
   requires a shared atomic reservation store and a shared job queue.

### Reviewer keys

Reviewer mode also supports a bounded offline search using the bundled
`scripts/offline_search.py` and `tests/fixtures/cache`. The optional local reader
appears only when the pinned weights are mounted. Keep this service private.
The server receives provider keys and the operator is part of the trust boundary.

For a private bring-your-own-key demo, set `ESP_WEB_REPLAY_ONLY=0`,
`ESP_WEB_BYOK=1` and a strong `ESP_WEB_TOKEN` as a deployment secret. Serve the demo over
HTTPS and share the access token with invited reviewers. They can select Gemini,
OpenAI, Anthropic or OpenRouter and run Designer or 2cc4. The operator key is
optional in this mode. Each run uses a separate process with the reviewer's key
and their provider's quota or billing. The same model is assigned to every agent
in the selected network. Keys are cleared from the form after submission and
excluded from the response and saved measurements.

The mode runs one reviewer request at a time and uses the existing hourly and
daily question limits. The public recorded replay remains available at
`/replay`. Studio runs as a separate service with its own provider configuration.

For a local container preview, set `ESP_WEB_TOKEN` and run
`docker compose --profile reviewer up --build reviewer`. The port is bound to
loopback. For hosted access, put the service behind an HTTPS proxy with your
intended reviewers' access policy. If the build server uses an enterprise CA,
pass its trusted CA file with `docker build --secret id=esp_ca,src=/path/to/ca.pem`.

## Limits

- **What is measured.** `2cc4`, with its Researcher on `gpt-5.4-mini` and its Coordinator on
  `gpt-5.4-nano`, answered 94.5% of 100 judge questions asked twice, against 84.0% for the
  designer's shape on `gpt-5.4-nano` (sign test p = 0.0007), with every search returning 10
  documents. On 40 fresh questions it answered 90.0% against 75.0% (p = 0.0215).
  The [README](https://github.com/Sivakumarraj/neuro-san-esp#the-most-accurate-network) has every figure
  and the logs they come from.
- **Not a pure structure result.** Its one document-reading agent runs a model 3.7× dearer per
  token. Promoting every specialist in the designer's shape bought it 2.5 points on the fresh
  questions, and `2cc4` still beat that control on 7 questions against 1, which on 40 questions
  is not significant (p = 0.0703).
- **It costs more.** 37% fewer tokens, but 94% more dollars a question than the designer's
  shape, which is still the cheapest network measured.
- **One task domain, one mutation.** Every question comes from the same invented company, and
  `2cc4` is one measured mutation of a hand-written seed, not a network the Predictor chose.
- **The Predictor is weak.** Trained on the twelve measurements it picks the best of three
  unseen networks 62% of the time against 33% by chance (`make ablation`), level with a rule
  that picks the network with the most agents.
