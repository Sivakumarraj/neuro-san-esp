# Security

This is an evaluation harness. It runs language-model agents that choose their
own tool calls, over a corpus, on a schedule someone else sets. The risks are
mostly about blast radius and about what gets recorded.

## What a candidate network can reach

**One tool: `CorpusSearch`.** It reads a fixed, synthetic, in-memory corpus
built at import from `esp/eval/world.py`. It takes a query string and returns
documents. There is no file path in its signature, no URL, no shell, and no
write path — a mutated network cannot acquire capabilities its operators do not
grant, because `toggle_search` only flips whether an agent may call the one tool
that exists.

**No network egress from a candidate.** Retrieval is deterministic term overlap
over an in-process dict. No embeddings service, no HTTP. The only outbound
traffic in the whole system is the model provider call.

**Deliberately synthetic data.** Nothing in Meridian Logistics is real: no real
company, person, address or contract appears in the corpus or the task set. A
prompt injected into a document could not exfiltrate anything of value even if
an agent obeyed it, because there is nothing of value there.

## Credentials

The operator CLI reads provider credentials from the environment or a private
`.env`. Supported variables include `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`,
`OPENROUTER_API_KEY` and `GOOGLE_API_KEY`. Keep keys out of scripts and commits.

The private reviewer accepts a key per request. Use the loopback launcher on a
trusted computer. It passes the selected key to a short-lived worker over stdin.
The worker uses a temporary home and inherits proxy and certificate settings.
Check those settings before using a real key. Process isolation does not protect
against a compromised host or an untrusted proxy.

Recognizable provider mismatches and questions containing the submitted key
are rejected before dispatch. Format checks cannot authenticate a key. Questions,
answers and downloaded JSON can still contain sensitive text. Keep secrets out of
questions and review exports before sharing. The invitation grants access until
the process exits. Close the server after the session.

Rotate any key that has been pasted into a chat window, an issue or a log,
whether or not it was used.

## What is recorded

Cache entries under `.esp-cache/` hold a candidate's accuracy, token count,
timings, and the **first 400 characters of each answer**. Answers are model
output about a fictional corpus, but they are model output: treat the cache as
untrusted text, not as something to render unescaped.

Treat cached evaluations as private. They contain network definitions, model
settings and task output. A genome hash identifies a design and provides no
confidentiality. The Docker context excludes private runs and runtime state.

## Failure modes that matter more than they look

**A quota failure is not a bad topology.** If the provider refuses, the
candidate scores zero, and an unguarded harness will conclude the network was
bad and select against it. `esp/eval/runner.py` refuses to cache any evaluation
where a task hit a provider quota, and `esp/eval/failover.py` moves to another
model rather than recording the zero. This is the single most important
correctness property in the repository.

**Timeouts are bounded, not open.** `MAX_EXECUTION_SECONDS` and `MAX_STEPS` cap
what one agent can spend. They exist to stop a runaway loop, and the time budget
is deliberately larger than the model needs because it must also cover queueing
behind the rate limiter.

## Reporting a vulnerability

Please report a vulnerability privately, through GitHub's private vulnerability
reporting on this repository (**Security → Report a vulnerability**), not in a
public issue. Include what an attacker controls, what they reach, and the
smallest reproduction you have. Reports are acknowledged within a week.

## Private measurement data

The live web service can store questions, expected answers, replies and errors
in SQLite. Report links identify jobs and should stay private. Set a strong
`ESP_WEB_TOKEN`, restrict access to the state directory and use HTTPS on any
remote connection. Key masking is a precaution. Do not submit credentials or
sensitive data. All authorized users share one security boundary. Use replay
for public demos. See [storage and retention](SERVING.md#measurement-history).

## The public web page

In operator-funded mode, `apps/web/serve.py` caps questions and measurement runs per
UTC day, gives each visitor a share per hour, and keeps the day's counts in
`ESP_WEB_SPEND_FILE` so a restart does not reset them. Any error shown to a visitor passes
through a filter that replaces anything shaped like a provider key, because provider errors
sometimes echo request details. A visitor can never upload a network: a network names Python
classes to import, so accepting one would be accepting code. Every request body must declare
its length and is refused above 400 KB before any of it is read; the schema then bounds each
field, and a malformed request is answered without echoing what was sent. Errors a visitor
sees have server file paths hidden as well as keys, the page cannot be framed by sites other
than huggingface.co (`ESP_WEB_FRAME_ANCESTORS` changes that), and there are no `/docs` or
`/openapi.json` pages. Every failure is logged whole, keys masked, to the server's own log
while the visitor sees one line.

## Dependencies and known advisories

Every direct dependency is pinned exactly in `pyproject.toml`, and `requirements.lock` pins
the whole runtime tree the Docker images install. Upgrades are deliberate commits that re-run
`make validate`.

- **Accepted exception on 23 December 2026.** The runtime pins Pillow 13.0.0.
  [CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) affects ImageMath.
  The [maintainer advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)
  currently reports no patched release. The application does not call ImageMath directly
  or accept untrusted TIFF input. CI therefore ignores only this CVE in `pip-audit`
  while keeping the dependency audit blocking for every other known vulnerability.
  Remove the exception as soon as a patched Pillow release is available, update the pins,
  regenerate the lock and rerun the audit, report tests and container checks.
- **JSON serialization.** The old runtime pinned orjson 3.12.0 through
  langgraph-sdk 0.4.6 and langsmith 0.14.1. To address PYSEC-2026-4403 through
  PYSEC-2026-4406, both the project and the image lock pin langgraph-sdk 0.4.17,
  langsmith 0.18.0 and meteorjson 3.13.0. Neither SDK requires orjson in this
  configuration. [Trail of Bits describes meteorjson as a temporary fork](https://blog.trailofbits.com/2026/12/10/unpatched-critical-vulnerabilities-in-orjson/).
  Recheck both SDKs and the fork on each dependency refresh. Rebuild images
  and create a fresh virtual environment. Updating an existing environment
  in place can leave an unused orjson distribution installed.
- **PDF tests.** The dev extra uses pypdf 6.21.4 after the advisory check
  flagged 6.19.0. The runtime images do not require this test reader.
- **click.** [PYSEC-2026-2132](https://osv.dev/vulnerability/PYSEC-2026-2132)
  was withdrawn. The runtime still uses 8.3.3, which is what `requirements.lock` and the
  images install. The `studio` and `dev` extras cannot follow yet: nsflow depends on gTTS,
  and gTTS 2.5.4 (the newest) requires `click<8.2`. That leaves 8.1.8 in a developer's
  environment running `make studio`, never in the runtime image. Nothing in this project
  passes untrusted input to a click command line.
