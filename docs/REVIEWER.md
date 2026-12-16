# Try Neuro-SAN ESP

Can a small number of paid evaluations help us choose which agent networks to test next?

Neuro-SAN runs the agents. ESP generates variations and uses earlier measurements to
estimate which ones deserve a live trial. The browser separates predictions, new answers
and recorded results. This build is a private research preview.

## Start on Windows

1. Extract the entire ZIP into a short path such as `C:\ESP`. Open the extracted project folder.
2. Double-click **Start-ESP.cmd**. On a fresh machine, install Python 3.12 with the Windows
   Python launcher first. The first start creates a virtual environment and installs the
   locked dependencies from the internet. Keep the console open while using the page.
3. Leave **ESP search** selected and press **Start**. No provider account is required.
   Use **Download run data** to keep the prediction report.
4. To see actual generation, select **Local reader** if available, or choose a provider.
   The question is filled in. Press **Start** once and wait for the answer.
5. Press Ctrl+C in the console to stop. Relaunch if you refresh and lose the invitation.

On other systems use Python 3.12 in a fresh virtual environment from the repository root.

```bash
python -m pip install -r requirements.lock
python scripts/start_reviewer.py
```

The launcher binds to 127.0.0.1 on an available port and opens the default browser.
It creates an invitation for that server process. The page removes the invitation from
the address bar and keeps it in memory. Keep the launch URL private. A browser refresh
drops the invitation. For a noninteractive HTTP check use `python scripts/start_reviewer.py --check`.
This check makes a local inference if weights are present and never sends a provider request.

The December development environment used Python 3.12.13, Neuro-SAN 0.7.5, NumPy 2.5.3
and LangChain Core 1.8.5. The clean-install lock specifies LangChain Core 1.6.5.
On 15 December a fresh Windows Python 3.12 environment installed the lock, passed
`pip check` and ran `python scripts/start_reviewer.py --check` using cached weights.
The four drivers loaded. Cloud authentication remains untested in this build.

## What Start runs

| Choice | Input and execution | How to read the answer |
| --- | --- | --- |
| ESP search | Fits a predictor on 12 saved evaluations and mutates up to 200 designs. | Scores are estimates. A tie means the predictor cannot choose a unique winner. |
| Local reader | Choose Best match, Top three or Follow record links. One Neuro-SAN agent runs FLAN-T5 Small. | This tests local inference. It cannot validate a multi-agent design. |
| Provider | Runs Designer or 2cc4 once with the selected model and your own key. | Check the answer, call count, token count and latency. Custom questions may have no reference. |
| Recorded comparison | Opens the earlier C3 and Designer trials. | This is historical evidence, including missing responses. C3 differs from 2cc4. |

Cloud mode lists installed drivers. An installed driver does not guarantee model access.
Use a restricted test key on a machine you trust. The browser sends the key to the ESP
server, which passes it to a temporary provider worker. The field clears on submit.
The application does not save the key in its report or browser storage. Do not put secrets
in the question. Downloads contain the question and answer. Provider requests may incur
charges even if a connection drops. Request limits do not guarantee a dollar ceiling.

## Reproduce the optional local baseline

The ZIP excludes model weights. If the files are already in the default Hugging Face
snapshot cache, the local choice appears automatically. Otherwise place
`model.safetensors` and `tokenizer.json` from the
[pinned FLAN-T5 Small snapshot](https://huggingface.co/google/flan-t5-small/tree/0fc9ddf78a1e988dac52e2dac162b0ede4fd74ab)
in one directory and set `ESP_FLAN_DIR` to its full path before launching.
The loader verifies both SHA-256 digests before using the checkpoint.

```bash
python scripts/verify_reader.py
```

The experiment runs each of the 17 built-in questions twice through the authenticated
app using an in-process HTTP client. Only the retrieval count changes. The NumPy
implementation uses English unigram segmentation, at most 512 input tokens and 24
greedy output tokens. It has no verified equivalence to the Transformers implementation.
The task grader runs after generation. Neuro-SAN token counts are estimates.

For the three-mode comparison run `python scripts/verify_reader.py --linked`.
In the browser select **Local reader**, then **Follow record links**. Try
“Incident INC-4402 affected a contract. Which city is the depot for that contract
located in?” Check the retrieved filenames and download the report. The expected
answer is Ulverston. See [results and limitations](RESULTS.md#linked-local-reader).

## Evidence from 13 December 2026

- Chrome returned 200 proposed designs. Eight tied at 0.8962. The token predictor failed
  the comparison with shuffled data, so the search excluded it from ranking.
- [All 34 local responses](../results/verification/2026-12-13-reader.json) include misses.
  One document passed 2/17 and three passed 1/17. Only one of the 34 replies exactly
  matched its canonical reference after trimming whitespace and ignoring case.
  Both D08 replies included the right name followed by "Loading bays". The name
  grader accepts that text. The local model is a weak baseline.
- Cloud endpoints timed out before authentication here. The
  [November comparison](../results/meridian-review/gemini-2026-11-30.json) remains historical.
  The [results](RESULTS.md) include the paired analysis and fresh-set uncertainty.

## Fixed-model budget replay

Run `python -m scripts.budget_replay` from the project root. This simulation uses
the same 17 Meridian tasks and excludes two genomes with agent-level model overrides.
The remaining ten specify Gemini 3.1 Flash Lite throughout. Historical settings
predate input digests, so identical runtime conditions cannot be verified.

Seed 42 reserves two mutants after sorting by hash and shuffling. The other eight
measurements include Designer (0.7761), a fixed reference. Each search gets one
more label. Random selection samples the held pair. Evolution tries up to 200
mutations per parent in descending fitness order and takes the first matching child.
Guided selection ranks the same two reachable children when the quality gate permits.

Both objectives failed the gate. Guided selection fell back to evolution. All three
chose `cd06778520823bc3` (0.8368), leaving the best fitness unchanged at 0.8441.
This single step conditions on previously measured children. It cannot estimate
multi-generation performance, generalization or provider cost savings.

For the separate prospective experiment, `python scripts/experiment.py` prints
the plan without calling a provider. It compares predictor selection with shuffled
offspring from the same breeding process, then judges both winners and Designer
on 100 held-out questions. The default plan estimates at least 56,400 model calls.
The `--go` option starts paid execution. Leave it off for offline review.

## What would change the conclusion

Freeze a new test set before choosing the winner. Compare the designer, random search
and ESP with the same search budget. Hold the model, tools, retrieval count, prompts
and scoring policy constant when testing topology alone. Report all attempts, missing
answers, paired uncertainty, latency and cost. Repeat with a second domain.
If ESP cannot beat random search under that budget, report that finding.

Before any public launch, verify the current cloud path on a clean machine, set
a provider-side budget, and test concurrent users, restarts and privacy controls in
the target deployment. The private launcher allows a single experiment at a time.
