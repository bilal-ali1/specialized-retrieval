# Proposal-aligned descriptive contrasts: analysis timing note

December 15, 2026, during Qwen inference and before its accuracy summary was inspected: a reread of the original proposal highlighted that H1 directly compares misleading/inapplicable evidence with irrelevant evidence, and H3 asks about retrieval-harm reduction relative to the original no-retrieval baseline.

The frozen v1/v3 inferential families remain unchanged: eight curated accuracy comparisons against baseline, two primary 100-label H3 accuracy comparisons against standard retrieval, and four between-model unconditional harm-event comparisons. These do not by themselves provide a direct H1 conditional-harm contrast. They must not be relabeled as that direct test.

The comparison report therefore adds descriptive paired event-rate contrasts, without new confirmatory p-values:

- H1: within each model's initially correct baseline questions with both evidence responses valid, compare conflicting versus irrelevant correct-to-wrong events. Report both conditional harm rates and paired-bootstrap difference intervals.
- H3: within each model's initially correct baseline questions with standard and filtered responses valid, compare the two retrieval conditions' harm-event indicators. Also retain filtered-versus-baseline harm/correction metrics, alongside the prespecified filtered-versus-standard accuracy comparison. The 100-label budget remains primary; 25/50 remain exploratory.

Intervals resample the matched initially correct question pairs (2,000 draws, seed 2952), so their interpretation is conditional on the observed valid baseline subset. Zero events or small samples can yield degenerate empirical intervals and do not prove zero risk. Missing answers and denominators remain explicit.

GPT-OSS results had already been seen, including its seven conflicting and ten irrelevant harm events. This supplement is proposal-motivated and secondary/descriptive; it is not claimed as a newly preregistered confirmatory result. No evidence, question membership, model settings or request plans were changed, and no Qwen outcome was used to choose this addition. Keep this timing disclosure with the final report.
