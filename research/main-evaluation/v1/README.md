# Main evaluation freeze v1

The user approved the screening documents and proceeding on December 15, 2026. `cohort-decisions.csv` adopts the existing proposal: 142 complete curated cases and 185 broader screened cases. It does not change gold keys, replace excluded questions, or independently certify clinical bundle quality. Original source worksheets and splits remain unchanged.

`curated-evidence-manifest.csv` fixes 426 bundles by original passage IDs, passage hashes and annotation hashes. Full annotations/text and filter snapshots are retained locally. `freeze.json` records public/local artifacts, data, protocol, implementation, models and plan hashes. Cohort-policy approval and imported AI-label provenance are distinct.

See [the analysis/execution protocol](../../../docs/main-evaluation-v1.md). H3 budgets 25/50/100 and threshold 0.5 are fixed; no new training or budget selection from main outcomes. The 100-label filter is primary; smaller budgets are exploratory.

| View | Tasks |
|---|---:|
| Curated, 142 questions × 5 conditions × 2 models | 1,420 |
| Broader baseline/standard, 185 × 2 × 2 | 740 |
| Each H3 budget, 185 × 1 × 2 | 370 |
| Three H3 budgets | 1,110 |
| Shared baseline/standard tasks reused | -568 |
| Unique requests | **2,702** |

Local preparation lives at `runs/main-evaluation-v1/`: `inputs/`, `snapshots/`, per-view `views/*/plan.json`, and the consolidated `experiment/plan.json`. Response raw text stays local; every view maps to task IDs in the consolidated plan. Do not count reused observations as independent repetitions.

Verify after committing the freeze:

```bash
python3 scripts/run_frozen_main.py
```

Run a bounded first batch, then resume the same plan (completed tasks are skipped):

```bash
python3 scripts/run_frozen_main.py --live --max-calls 8
python3 scripts/run_frozen_main.py --live --max-calls 20
```

At 30-second pacing, the full union requires roughly 23 hours plus API latency if uninterrupted; free-tier daily limits can extend it across days. Default use is dry-run. Explicit `--live` makes requests, potentially billable; actual tier/charges are not audited. Keep the run resumable rather than changing models/settings to get around a quota error. Inspect `progress.json` for completion counts; preserve saved API failures and use explicit `--retry-errors` only after resolving the cause.

The runner verifies committed freeze/protocol bytes, every recorded local input/plan/snapshot hash, the inference implementation hash and task membership before execution. `execution-provenance.json` records the full freeze commit and plan hash before any request. If verification fails, investigate; do not overwrite the record to make it pass.

The prepared H3-only views do not by themselves include reference baseline/standard responses. Final reporting must join shared task IDs into cohort-specific comparisons and implement the prespecified McNemar/Holm analyses. The generic union report must not combine different filter budgets as one condition. These analysis additions remain work to complete; none of the main outcome results have yet been interpreted.

Keep future corrections/version changes separate from v1. Do not change evidence or cohorts based on main model performance.
