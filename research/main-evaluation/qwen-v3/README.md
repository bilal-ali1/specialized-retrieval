# Qwen second-model evaluation v3

User-approved replacement of Gemini with Qwen 3.8 27B through Cerebras on December 15, 2026. Read [the model amendment and analysis policy](../../../docs/qwen-second-model-v3.md) before interpreting the comparison.

`freeze.json` anchors 1,351 paired Qwen tasks, all code/protocol/plan hashes, parent lineage, and fixed operational pacing. Exact question/options/passage text, evidence hashes and cohort/filter membership match the completed GPT-OSS/Cerebras v2 plan. Only model identity and required reasoning transport change; Qwen uses parsed reasoning, scored solely from final answer content. Model-native low reasoning does not mean equal reasoning computation across models. Parameter counts differ (27B versus 120B).

The original v1, GPT-OSS v2 and their responses remain intact. No Qwen research output was used to select this model or its settings. Selection followed shared API availability and billing constraints after GPT-OSS results had been seen; disclose this chronology.

Views: 142 curated questions × five conditions = 710 tasks; 185 broader baseline/standard questions = 370; three H3 budgets × 185 = 555; 284 identical baseline/standard slots are reused. Unique Qwen requests: **1,351**.

Local run directory: `runs/main-evaluation-qwen-v3/`. Plans, parent task mapping, raw responses, execution provenance and progress remain local. Raw parsed reasoning must not be inserted into prompts or public predictions.

```bash
python3 scripts/qwen_evaluation.py run
python3 scripts/qwen_evaluation.py run --live --max-calls 8
python3 scripts/qwen_evaluation.py run --live
```

The default command verifies only; `--live` is required for requests. The sequential executor uses a two-second minimum between request starts, bounded retries and saved incremental responses. Expected duration is 45-75 minutes if quota and latency permit. It skips completed tasks; valid answers are never resampled. After resolving an API error, use explicit `--retry-errors` to retry only failed tasks. Do not edit frozen code/settings or overwrite this directory to resume.

Produce separate curated and automatic/H3 views after completion. Pair the two models by frozen question/condition/budget, since both have the same provider name. Preserve all missing/nonanswer statuses and the prespecified eight-test curated, two-test primary H3, and four-test between-model harm families. The 100-label filter remains primary even if an exploratory budget looks better.
