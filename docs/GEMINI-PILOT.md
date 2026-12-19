# Gemini pilot · 16 December 2026

**Partial run.** The same two reviewer networks answered 40 matched questions.
2cc4 used fewer reported tokens on both sets. Just one matched question
separated their accuracy. This comparison cannot establish a search advantage.

| Set | Matched | Network | Correct | Tokens | Calls | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| Fitness | 15/17 | Designer | 11 | 46,766 | 112 | 617.98 |
| Fitness | 15/17 | 2cc4 | 11 | 37,519 | 103 | 555.85 |
| FRESH | 25/40 | Designer | 12 | 103,473 | 256 | 1,185.71 |
| FRESH | 25/40 | 2cc4 | 13 | 89,886 | 206 | 965.37 |

The [frozen record](../results/verification/holdout/gemini-pairs-2026-12-16.json)
includes 83 saved answers, 731 reported calls and seven interruptions.
Usage excludes interrupted attempts. The table excludes three unpaired answers.
An earlier five-question pilot is separate. FRESH is a historical replication
set previously used in this project.

The reviewer pinned both networks to `gemini-3.5-flash-lite` with retrieval
width 10, a 20-step setting and a 90-second execution setting. Response
metadata identified Gemini without independently confirming the exact version.
Network order alternated. The conversational prompt invites explanations.
Both answers on each of T14–T16 contained the expected number alongside other
numbers. The unchanged numeric grader rejected them. Scores reflect format
compliance as well as reasoning.

Designer timed out on T06, 2cc4 on T08 and both on F21. Transient failures on
T06 and F17 succeeded on retry. Quota stopped 2cc4 on F27. F28–F40 were
unattempted. Missingness may favor easier questions.

## Resume locally

The original 83 responses leave 31 gaps across 57 questions and two networks.
The extra report.json file is a summary. The offline command verifies that
the archive matches this count and reports outstanding v2 responses.

```powershell
$py = Get-Content .esp-python-path
& $py scripts/gemini_pairs.py --only-missing-v1 --expect-gaps 31
```

Only run the next command with billing disabled and free quota available for
gemini-3.5-flash-lite. It prompts for the key without saving it and sends
benchmark questions to Google. The script cannot check account billing.

```powershell
& $py scripts/gemini_pairs.py --only-missing-v1 --expect-gaps 31 --free-tier-confirmed --prompt-key --retry-limits 2
```

Rerun the offline command to check progress. The original gap count stays
31. The remaining count drops as v2 checkpoints are written. Resume with
the same live command after quota resets. Each invocation attempts each
eligible gap once. A checkpoint gets at most two extra attempts after
time or step limits. Two consecutive limits stop the invocation. Inspect
persistent failures before changing the protocol.

Keep the code and archive fixed. V2 validates genome, corpus and grading
source. Without --only-missing-v1 the runner targets a full v2 evaluation.
Use --legacy alone for the archived summary. Keep v1 and v2 scores separate.

## Offline analysis

Run `python -m scripts.pilot_stats` from the repository root after installing
the project. It regrades the frozen answers and reports paired results as JSON.
Positive mean gains favor 2cc4. Accuracy gains are proportions. Resource gains
are absolute savings per question. The percentile intervals resample question
pairs 20,000 times with seed 42. Exact two-sided sign tests drop ties and use
Holm adjustment across four metrics within each set. Questions share records,
and the analysis was exploratory. Counting time limits as incorrect on the 43
questions attempted by both networks gives Designer 24 and 2cc4 25.

The [cached replay](../results/verification/holdout/equal-budget.json) uses
`scripts.budget_replay.replay(measurements.load(), seed)` for seeds 0 through 9.
Each method gets eight starting measurements and one child evaluation. Mean
selected fitness was 0.80592 for random search, 0.81270 for unguided evolution
and 0.81591 for guided evolution. Guidance won once, tied eight times and lost
once against unguided evolution. Seven distinct overlapping splits cannot
establish a search advantage. This historical replay is separate from Gemini.
