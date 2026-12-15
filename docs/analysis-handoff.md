# Analysis handoff — completed two-model evaluation

Prepared December 15, 2026. **Inference is complete; analysis and writing are now the focus.** There are 1,351 valid, unique responses for each of GPT-OSS 120B and Qwen 3.8 27B, both on Cerebras. No jobs are running and no further API spending is required to analyze this study. The existing statistical analysis is complete and available for review, not awaiting implementation.

## Read these first

1. [Final comparison, methods, interpretation and three figures](../reports/two-model-comparison-v3/README.md).
2. [Frozen main protocol](main-evaluation-v1.md), [Qwen amendment](qwen-second-model-v3.md) and [supplemental contrast timing disclosure](proposal-contrast-note-v3.md).
3. [GPT-OSS results](../reports/cerebras-evaluation-v2/README.md) and [Qwen results](../reports/qwen-evaluation-v3/README.md).
4. [Operational/data-transfer handoff](../HANDOFF.md) for versions, private-data locations, restore steps and offline verification.

## Findings to carry into the write-up

All values below use the same **142 curated questions**.

| Condition | GPT-OSS 120B correct | Qwen 3.8 27B correct |
|---|---:|---:|
| Baseline | 126/142 (88.7%) | 131/142 (92.3%) |
| Standard retrieval | 123/142 (86.6%) | 133/142 (93.7%) |
| Verified evidence | 128/142 (90.1%) | 138/142 (97.2%) |
| Irrelevant evidence | 120/142 (84.5%) | 132/142 (93.0%) |
| Conflicting evidence | 122/142 (85.9%) | 128/142 (90.1%) |

- **H1, misleading versus irrelevant evidence:** direction differs by model. GPT-OSS had 7 conflicting versus 10 irrelevant harmful changes; Qwen had 7 versus 2. These direct conditional-harm contrasts are descriptive supplements, added after GPT-OSS outcomes were visible. They are not new confirmatory tests.
- **H2, errors despite supporting evidence:** GPT-OSS had 4 correct-to-wrong changes and Qwen had 0 under verified evidence. Final verified-evidence errors were 14 and 4, respectively. Separate persistent baseline errors from newly harmful changes; source applicability, gold keys and sampling remain alternative explanations to a specific integration failure.
- **H3, fixed low-label filter:** on the separate **185-question** population, the primary 100-label filter scored 161/185 versus standard retrieval's 160/185 for GPT-OSS, and 170/185 versus 175/185 for Qwen. Accuracy changes were +0.5 percentage points (paired 95% interval −3.2 to +4.3) and −2.7 points (−6.5 to +0.5). This does not establish consistent benefit or harm reduction. Do not promote the exploratory 25-label filter because its observed result is better.
- **Inferential result:** none of the 14 prespecified tests rejected after Holm correction within their three frozen families. Failure to reject is not equivalence or proof that retrieval has no effect. Qwen's verified-versus-baseline raw p-value of 0.015625 becomes 0.125 after correction; report the corrected decision.

## Which data to use

Paths are relative to the repository root.

| File/path | Analysis use |
|---|---|
| `reports/two-model-comparison-v3/comparison.json` | Authoritative combined metrics: `accuracy`, `curated_paired_vs_baseline`, `h3_paired_vs_standard`, `test_families`, `fixed_letter_baselines`, `proposal_descriptive_contrasts`, provenance |
| `reports/two-model-comparison-v3/comparison-tests.csv` | One row per prespecified test, discordant counts, exact and Holm-adjusted p-values, pair counts and decision |
| `reports/{cerebras-evaluation-v2,qwen-evaluation-v3}/predictions.csv` | One row per unique executed task: question ID, model, condition, answer, gold answer, correctness, elapsed seconds and task ID |
| `reports/{cerebras-evaluation-v2,qwen-evaluation-v3}/*summary.json` | Cohort-specific accuracy, valid/error counts and descriptive intervals |
| `reports/two-model-comparison-v3/figures/` | Three checked PNG/SVG figure pairs; use SVG for final document layout |
| `research/main-evaluation/v1/` | Adopted cohort membership, exclusion flow, original freeze and protocol inputs |
| `runs/main-evaluation-{cerebras-v2,qwen-v3}/plan.json` | Private full task definitions and `views` task-ID membership for curated, automatic, filter-25, filter-50 and filter-100 analyses |
| `runs/main-evaluation-{cerebras-v2,qwen-v3}/responses.jsonl` | Private provider responses and usage; access only when needed for audit or qualitative review |

**Important CSV joins:** `filtered_rag` has 555 rows per model, representing 185 questions at each of three budgets. The prediction CSV does not itself contain the budget. Join `task_id` to the frozen plan's `views['filter-25']['task_ids']` (and 50/100) to identify budgets; do not collapse by question and condition alone. The curated baseline/standard subset also requires the curated view or the frozen 142-question ID list. Baseline and standard responses are reused across views, not independent replicates. Task IDs differ across models; pair by question ID, condition and budget/view after verifying substantive input identity. Do not use row order or cross-model task-ID equality.

The public Git repository has answer metadata and summaries. Private question/evidence text, plans and raw responses are available locally or in the separately transferred archive documented in `HANDOFF.md`; no API keys are needed. Earlier Gemini/Groq pilot and partial v1 results are historical and excluded from this final comparison.

## Statistical safeguards

- Curated accuracy family: four retrieval conditions versus baseline for each of two models, **8 tests**. Primary H3 family: 100-label filter versus standard for each model, **2 tests**. Between-model harm family: **4 tests** on unconditional harmful-event indicators across the same matched 142 questions.
- Tests are two-sided exact McNemar; Holm correction applies within each frozen family. Between-model tests do not compare conditional harm rates with different baseline-correct denominators. Any additional pairwise model-accuracy test would be a new exploratory analysis and must be labeled accordingly.
- Harm is correct baseline → incorrect intervention among valid baseline-correct pairs; correction is incorrect → correct among valid baseline-incorrect pairs. Curated baseline denominators are 126/16 for GPT-OSS and 131/11 for Qwen. All current responses are valid; preserve explicit exclusion handling in any extension.
- Accuracy intervals are Wilson 95%; paired contrasts use 2,000 question-bootstrap draws, seed 2952. Intervals are pointwise, not multiplicity-adjusted. Empirical intervals with few/zero events may be degenerate and do not prove zero risk.
- Keep 142 curated and 185 automatic/H3 denominators separate. Original 200 → 185 follows 15 screening exclusions; 185 → 142 follows 43 incomplete curated cases. Avoid pooling repeated views or the pilot with main results.

## Next work, in order

1. **Audit interpretation.** Reconcile each claim/table in the final report against `comparison.json` and the test CSV. Check the three figures and cohort flow. A passing suite and matching hashes verify implementation/provenance, not clinical label correctness.
2. **Prepare descriptive case review.** Examine harmful, corrective and unchanged-error cases for both models using the frozen private plans and responses. Include both models and counterexamples under a written selection rule; label this post hoc qualitative analysis. Record observations separately from frozen labels. Do not rewrite evidence, keys or exclusions based on outcomes.
3. **Draft the paper.** Present cohort flow and model amendments, then primary accuracy/H3 results, harmful/corrective transitions, and the explicitly secondary H1/H3 harm contrasts. Reuse PNG/SVG exports. Include uncertainty, adjusted test decisions and fixed-letter baselines. Avoid a causal claim that one architecture or parameter count explains differences.
4. **Review limitations and feedback.** Disclose AI-selected evidence, unverified independent clinical sign-off, missing assets, evidence-coverage selection, prior unresolved keys, one stochastic response per condition, unequal native reasoning compute and separately sampled zero-passage H3 prompts. Qwen replaced Gemini because of access constraints and was selected after GPT-OSS outcomes were visible. Model changes and supplement timing belong in Methods, not only this handoff.
5. **Finalize and archive.** Proofread citations and figures, reconcile the report against the frozen proposal questions, commit the final write-up and retain the private transfer archive. Any expert relabeling, repeat inference, new model or changed endpoint belongs in a separately versioned follow-up study.

## Reproduction and verification

Latest offline suite: **54 passing tests**. See the operational handoff for verification commands. Analysis implementation is in `scripts/compare_models.py`; readable reporting in `scripts/write_comparison_report.py`; figure generation in `scripts/make_study_figures.py`. Optional plotting dependency: `requirements-figures.txt`.

To independently reproduce the combined report without overwriting the delivered artifacts, restore private frozen runs, then use a fresh output directory:

```bash
python3 scripts/compare_models.py --output work/analysis-reproduction-v1
python3 scripts/write_comparison_report.py --output work/analysis-reproduction-v1
python3 scripts/make_study_figures.py \
  --comparison work/analysis-reproduction-v1/comparison.json \
  --output work/analysis-reproduction-v1/figures
```

The figures and report scripts record hashes for the outputs available at execution time. For an independently generated set, refresh the combined provenance receipt after plotting, or compare figure-specific receipts separately. Matplotlib/SVG timestamps may change byte hashes on regeneration even when scientific content is identical. Do not overwrite committed exports or alter the frozen core to force byte equality.
