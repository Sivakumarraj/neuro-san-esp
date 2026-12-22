# Gemini answer audit

The historical grader passed 53 of 114 replies. A retrospective review of
the same replies credited 99 answers. Both networks gave 34 clear correct
answers on the 40 fresh tasks under this review. These observations cannot
establish which network would perform better under a new prompt.

| Suite | Network | Rows | Original | First line | Reviewed | Ambiguous | Bare |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Fitness | designer | 17 | 13 | 16 | 16 | 0 | 0 |
| Fitness | 2cc4 | 17 | 13 | 15 | 15 | 0 | 1 |
| Fresh | designer | 40 | 13 | 33 | 34 | 4 | 1 |
| Fresh | 2cc4 | 40 | 14 | 34 | 34 | 1 | 2 |
| Total | both | 114 | 53 | 98 | 99 | 5 | 4 |

## What changed in the review

The original grader checked the full reply. Some questions requested a
number only while the conversational network requested an explanation.
The first-line column applies the same grader to the opening line as a
diagnostic. I reviewed the complete text for conflicting claims, including
all 46 rejected replies whose opening passed. Each of those 46 supplied
the right value and a consistent calculation or count. The grader rejected
other numbers in the explanation. Each network lost three such answers on
fitness and twenty on fresh.

- Designer F28 spelled out “Three” and confirmed the count with 2 + 1.
  Both automated legacy checks missed it.
- On T08, twenty contract references tie at two incidents each. The 2cc4
  reply named no winner and claimed every reference appeared once. The
  original grader found accepted references in its evidence list. The
  designer named a tied winner but also gave the wrong frequency. The
  review credits the requested reference. Withholding that credit would
  bring designer fitness to 15/17.
- Designer F04, F37, F39 and F40 and 2cc4 F12 opened with a wrong answer
  and later reached the correct result. All five count as zero. Crediting
  the later results would give fresh scores of 38/40 and 35/40 respectively.
- The review checks answer correctness. Evidence quality needs separate
  evaluation. For example, 2cc4 F17 named the right manager via an invented
  contract. The ledger records selected evidence issues.

This was a single retrospective review with access to the key. It does
not provide independent blinded adjudication or fresh trials.

## Future fitness runs

The `answer-only-v1` protocol asks for one bare value. The grader compares
the entire reply with one accepted option, allowing case, spacing, a final
period and correctly grouped thousands. It rejects prose, extra figures,
multiple alternatives, contradictions and evidence-only matches. The bare
column measures compatibility of old replies with this format. Those
trials used a different prompt, so 4/114 cannot forecast new accuracy.

`evaluate` uses this protocol. Its cache digest includes the protocol
version and prompt. Direct callers select `run_suite(..., benchmark=True)`.
Free-form measurement and historical replay retain the original grader.

## Reproduction

The [sanitized ledger](answer-audit.json) contains one verdict and rationale
per task and network, without raw replies. Run
`python -m pytest -q tests/test_answer_audit.py` to verify totals offline.
With the local checkpoints available, `python scripts/audit_answers.py`
rebuilds the ledger from `runs/gemini-final` and `runs/gemini-v2`, skipping
`report.json`. It checks all original scores and the reviewed snapshot
digest before writing. The annotations apply only to these exact records.
The raw archive stays local and unchanged.
