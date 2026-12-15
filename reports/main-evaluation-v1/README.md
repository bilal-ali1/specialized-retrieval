# Main evaluation v1 - technical start

December 15, 2026: **16/2,702 unique tasks completed, all valid; 2,686 unattempted.** No background process is running at this snapshot. This is a completion/integrity check, not the main results report; partial accuracy has not been summarized or used to alter inputs.

The first question has responses from both models for baseline, standard retrieval, verified, irrelevant, conflicting and H3 budgets 25/50/100. Shared baseline/standard tasks count in multiple views but execute once. All recorded input, snapshot, protocol and plan hashes still verify. Returned model identifiers match the requested identifiers.

- Freeze commit: `3fb32352838ffe94ecd6e59c9954fc6ec9612a2a`.
- [Frozen protocol and run instructions](../../research/main-evaluation/v1/README.md).
- `progress.json`: saved task counts, per-view coverage and raw-response hash.
- `execution-provenance.json`: freeze commit and hashes recorded before main requests.
- Raw responses remain local at `runs/main-evaluation-v1/experiment/responses.jsonl`.

Resume from the checkout root:

```bash
python3 scripts/run_frozen_main.py --live --max-calls 20
```

Completed tasks are skipped. Increase the operational batch cap as quota permits without changing any frozen inputs. Persistent API errors stop the invocation and remain in the raw log; inspect the cause before explicitly using `--retry-errors`. Keep partial responses and the original run directory. Do not interpret an incomplete run as final evidence.

After inference completes, implement/report the cohort-aware tests defined in the frozen protocol. Do not use the generic union report to pool all three H3 budgets. On transfer to another machine, copy `runs/main-evaluation-v1/` as well as the prior private data archive; the older archive predates these new main inputs/responses.
