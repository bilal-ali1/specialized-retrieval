# Cerebras GPT-OSS 120B evaluation - December 15, 2026

**Completed 1,351/1,351 unique requests, all valid**, in approximately 23 minutes at up to one request start per second. No saved API errors, malformed answers, refusals or resampling occurred. All raw responses were independently reparsed and matched to their frozen tasks. Input, code, parent freeze and request-plan verification passed after inference.

Provider freeze: [`6c45239267537a537bcc1204a4c138146ab5e9c5`](https://github.com/bilal-ali1/specialized-retrieval/commit/6c45239267537a537bcc1204a4c138146ab5e9c5). Model returned: `gpt-oss-120b`. The complete GPT-OSS side ran through Cerebras; the earlier Groq observations remain separate. Evidence selections and cohort IDs were inherited unchanged from v1.

## Curated comparison: 142 questions

| Condition | Correct | Accuracy | Correct to wrong vs baseline | Wrong to correct vs baseline |
|---|---:|---:|---:|---:|
| Baseline | 126/142 | 88.7% | — | — |
| Standard retrieval | 123/142 | 86.6% | 3 | 0 |
| Verified evidence | 128/142 | 90.1% | 4 | 6 |
| Irrelevant evidence | 120/142 | 84.5% | 10 | 4 |
| Conflicting evidence | 122/142 | 85.9% | 7 | 3 |

Baseline was correct on 126 and incorrect on 16 questions. Harm/correction rate denominators are these matched baseline groups, not 142. Verified evidence had a positive net accuracy change but also caused four initially correct answers to become wrong. Do not interpret aggregate accuracy as absence of harm.

## Automatic retrieval/H3: 185 questions

| Condition | Correct | Accuracy | Net change vs standard retrieval |
|---|---:|---:|---:|
| Baseline | 164/185 | 88.6% | — |
| Standard retrieval | 160/185 | 86.5% | Reference |
| H3, 25 labels (exploratory) | 165/185 | 89.2% | +2.7 percentage points |
| H3, 50 labels (exploratory) | 163/185 | 88.1% | +1.6 percentage points |
| H3, 100 labels (primary) | 161/185 | 87.0% | +0.5 percentage points |

The prespecified primary H3 model remains the 100-label model. Do not select the 25-label model as the new primary based on these outcomes. All three paired-bootstrap accuracy-change intervals versus standard retrieval include zero; the primary 100-label interval is approximately -3.2 to +4.3 percentage points. H3 retained no passages for 84/185, 92/185 and 96/185 questions respectively; those prompts match baseline content but were separately sampled under their H3 condition.

These are single-provider descriptive results. The two-model study remains incomplete, and the full prespecified paired-test/multiplicity families have not yet been reported. Model-hosting differences, AI-selected labels and unverified clinical sign-off remain limitations. The curated population is selected for evidence availability; do not pool its denominator with the broader population.

## Usage and files

Provider-reported totals: **1,084,689 input tokens; 116,025 output tokens including 95,210 reasoning tokens; 1,200,714 total tokens**. Of the input tokens, 535,424 were reported cached. Median observed request latency was 0.301 seconds. At the checked standard list rates, the estimate without any cache discount is **$0.47**; actual account charges/promotional credits were not audited.

- `curated-summary.json`: per-condition accuracy, Wilson intervals, paired events and descriptive intervals.
- `automatic-summary.json`: baseline/standard results for all 185 screened questions.
- `filter-{25,50,100}-summary.json`: each budget's cohort-aware reference and filtered results.
- `h3-versus-standard.json`: paired H3-versus-standard outcomes and passage-retention counts.
- `predictions.csv`: all 1,351 unique answers and task metadata, without source question/passage text.
- `usage.json`, `provenance.json`: usage and reproducibility records.

Raw responses, plan, task map and execution receipt remain local in `runs/main-evaluation-cerebras-v2/`. Run `python3 scripts/report_cerebras_evaluation.py --help` for the report command; existing report/analysis directories are protected from replacement.

Next: resolve the exact Gemini model and paid API access, freeze any model/provider amendment before its requests, complete that model's evaluation, then implement the full prespecified paired tests and final figures. Keep the original v1 and Cerebras v2 records intact.
