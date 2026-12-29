# Try Neuro-SAN ESP

Can a small number of paid evaluations help us choose which agent networks to test next?

Neuro-SAN runs the agents. ESP generates variations and uses earlier measurements to
estimate which ones deserve a live trial. The browser separates predictions, new answers
and recorded results. This build is a private research preview.

## Local network comparison

Use a trusted checkout on one computer. The local mode uses Qwen2.5 0.5B Instruct Q4_K_M on CPU.
On Windows x64, complete the [native prerequisites](../README.md#quick-start)
and run **Start-Local-ESP.cmd** from that Developer PowerShell session. The script checks the default
environment and installs the optional CPU package. The Windows wrapper itself still needs a Windows test.
On Linux or macOS, activate a clean Python 3.12 environment in the project root and run the following.
A compatible CPU wheel is required for this installation method.

```bash
python -m pip install -r requirements.lock
python -m pip install --only-binary=:all: llama-cpp-python==0.3.38 --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu/
python -m scripts.local_setup
```

The first start downloads the [491 MB checkpoint](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67)
into `~/.cache/neuro-san-esp/qwen-0.5b-q4_k_m.gguf`. Set `ESP_QWEN_FILE` to use your own copy
of that exact file. Both setup and inference verify SHA-256. A different file is refused.
The adapter uses a small tool prompt and greedy decoding. Weights stay outside Git.

1. Choose **Search and compare**. Keep the sample question and press **Start**.
2. Search fits the predictor to 12 historical measurements. For this single-model reviewer,
   search disables model reassignment, normalizes model overrides and removes duplicate genomes.
   A predicted score comes from the historical data. It cannot estimate local Qwen accuracy reliably.
3. The first proposal in the top tie and its parent run separately. Each gets the displayed
   attempt allowance. A tie in predicted scores is broken by generation order.
4. Read both answers, the reference and the agent paths. Download the JSON to retain both runs.
   The HOCON link exports the proposal. Each network uses the ESP corpus and may need the calculator.
   Local Qwen exports also require the ESP adapter, checkpoint and matching Python environment.

For manual selection, choose **ESP search**, press **Start**, then switch to **Local networks**
or an installed provider. Select one of the five displayed examples or its parent and press **Start**.
A new search replaces the private process registry. Restarting clears it. Run search again if an ID expires.
The browser accepts IDs only. Keep arbitrary HOCON in the trusted operator workflow described in
[SERVING.md](../SERVING.md). A network file can refer to Python classes.

The run file includes the source genome hash, the hash after model and instruction changes,
SHA-256 of the exported HOCON, task and corpus digest, reported model names when present,
usage and up to 128 changes of agent path. The local reader has a separate report format.
The server polls no external service for progress. The page reads a private progress endpoint
during execution. It never needs the provider key for progress.

### Repeat the local study

With `ESP_QWEN_FILE` set to the downloaded file, run this from the project root.

```bash
python -m scripts.review_study --out runs/qwen.json --questions 1 --limit 6
```

This compares the first ranked proposal, its parent, one uniform sample and Designer on F01.
The same command resumes missing rows. It reserves each row before dispatch, deduplicates identical
network IDs and leaves interrupted rows visible. A previous failure or interruption returns a nonzero
exit code. Use a new output file for an intentional retry or a changed protocol. Do not edit the ledger.
Increase the question count up to 40 to run a longer local study. Runtime can be substantial.
The attempt bound applies to local inference and instrumented ESP dispatches, including ESP retries.
Provider SDK retries can occur below that boundary. Service and browser timeouts may leave usage unknown.
The reviewer is single-process. Run separate deployments for independent private sessions.

## Start on Windows

1. Extract the entire ZIP into a short path such as `C:\ESP`. Open the extracted project folder.
2. For a recorded demo, open `site/index.html` directly. For interactive search, install
   Python 3.12 with the Windows launcher, Visual Studio C++ Build Tools and vcpkg.
   Follow the [native setup](../README.md#quick-start) for JPEG and zlib. From that same
   Developer PowerShell window run `.\Start-ESP.cmd` with internet access for the first
   install. Keep the console open. After setup, double-click the launcher to restart.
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
| Search and compare | Searches and runs the first proposal and its parent locally. | One question cannot establish superiority. |
| Local networks | Runs a selected network with the optional Qwen checkpoint. | Inspect the exported configuration and path. |
| Local reader | Choose Best match, Top three or Follow record links. One Neuro-SAN agent runs FLAN-T5 Small. | This tests local inference. It cannot validate a multi-agent design. |
| Provider | Runs a preset or a registered design once with your key. | Check the answer, call count, token count and latency. Custom questions may have no reference. |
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
