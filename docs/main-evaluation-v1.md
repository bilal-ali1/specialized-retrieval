# Main evaluation protocol v1

Adopted following the user's approval of the screening documents on December 15, 2026. This protocol is frozen after the pilot and before main inference. Prior pilot results were seen; evaluation-model outputs were not used for cohort/evidence/filter selection. Cohort-policy approval does not independently certify the clinical quality of imported AI labels.

## Populations and inputs

Use the 142 complete, screen-eligible questions for the five-condition curated comparison, and the 185 screen-eligible questions for automatic retrieval/H3. Apply the documented missing-asset, missing-summary and prior-key-concern exclusions to both models. Preserve the original random 200-question split; no replacements or gold-key edits. The 43 additional questions have incomplete curated bundles, not a screening failure. Freeze all source, annotation, filter, cohort and prompt/code hashes. Imported approved bundles retain their provenance; do not relabel them as new clinical certifications.

All curated conditions contain three unchanged original passages. Standard retrieval uses the frozen BM25 top three. H3 retains zero to three of those same passages. Existing 25/50/100-label models and threshold 0.5 are fixed without retraining, threshold tuning, or winner selection. Budget 100 is the primary H3 analysis as the maximum prespecified label budget; 25 and 50 are exploratory budget comparisons. The suspect development key `medqa-us-train-06622` occurs only in the held-out label diagnostic set, not any fitted training subset. Preserve the existing models; disclose this diagnostic limitation rather than revising labels after seeing evaluation performance.

Models/settings match the completed pilot: Gemini `gemini-3.5-flash-lite`, Groq `openai/gpt-oss-120b`, temperature 1, low thinking/reasoning, maximum output 4096. One valid answer per question/condition/provider; do not resample. Use exactly saved provider payloads. Thirty-second pacing and bounded HTTP retries remain operational settings, not model parameters.

## Planned requests and reuse

Curated view: 1,420 tasks. Broader baseline/standard view: 740 tasks. Three H3 views: 370 tasks each. Identical task IDs shared between views execute once. Expected union: **2,702 requests** after reusing 568 overlapping baseline/standard tasks. Keep separate observations for different conditions even when their payloads happen to match (for example H3 retaining zero passages); reuse only identical full task IDs. Never import pilot responses into the main run.

Order union tasks by frozen question order, then condition, then filter budget/provider to reduce time confounding. Preserve per-view task membership and all task-to-cohort mappings. Analyze each population on its own denominator; do not pool the 142 and 185 views or count shared responses twice as independent observations.

## Outcomes and inference

- Report valid-answer accuracy with Wilson 95% intervals, completion/status counts, and attempted accuracy counting nonanswers incorrect as a separate sensitivity measure.
- Against matched baseline, report correct-to-incorrect events divided by initially correct valid pairs (harm), incorrect-to-correct events divided by initially incorrect valid pairs (correction), and paired accuracy change. Undefined denominators remain null. Report excluded pairs explicitly.
- Primary curated comparisons: each of standard, verified, irrelevant and conflicting versus baseline, separately per model, on the 142 questions. Use two-sided exact McNemar tests for paired correctness; apply Holm correction across these eight tests. Harm/correction proportions remain separate descriptive outcomes with Wilson intervals.
- Primary H3 comparisons: budget 100 versus standard retrieval on the 185 questions, one paired correctness comparison per model; exact McNemar with Holm across two tests. Budgets 25/50 are exploratory; report estimates without selecting a best budget from evaluation performance.
- Secondary between-model comparisons: for each nonbaseline curated condition, compare per-question harm-event indicators on all 142 questions with exact McNemar, Holm across four tests. This is an unconditional event-frequency comparison; do not mislabel it as a test of conditional harm rates with different initially-correct denominators.
- Use paired question bootstrap for accuracy-change intervals (2,000 draws, seed 2952). Report conditional-rate differences with paired question resampling if needed, retaining undefined draws/denominators explicitly. Small or zero event counts require cautious interpretation; a degenerate empirical bootstrap interval is not proof of no risk.
- Report fixed-letter accuracy (all four letters, not a best letter selected as a model), filter retention/zero-retention rates, token counts, returned model versions and latency. H3 label-level AUC/precision/recall are development diagnostics, not evaluation answer accuracy.

The existing report command implements accuracy and baseline-paired descriptive metrics. Add the prespecified McNemar/Holm, H3-versus-standard, between-model comparisons and cohort-aware views before interpreting main significance; do not claim those tests already exist.

## Execution and deviations

Commit this protocol and freeze record before any main request. Verify committed bytes, local snapshots and task hashes before every invocation. Start with a small bounded technical batch and preserve it as part of the main run. Resume completed tasks without resampling; only explicit retries of recorded API failures are permitted. Preserve timestamps, raw responses and any failed attempts. Stop on persistent authentication, quota, model/version or schema problems. Changed prompts/settings/code/evidence require a new run directory/version and a documented deviation; never overwrite the frozen version.

Do not adapt evidence, screening, gold keys, thresholds or hypotheses to evaluation outcomes. Keep full-text/raw artifacts local. Publish versioned code, cohort flow, permitted answer metadata, results and provenance. Discuss AI-assisted labeling, unverified clinical sign-off, complete-case selection for corpus coverage, missing assets, passage-length imbalance and proposal-model changes.
