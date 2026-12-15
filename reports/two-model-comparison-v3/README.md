# Two-model evaluation: GPT-OSS 120B versus Qwen 3.8 27B

Both model evaluations are complete: **1,351 unique requests per model; 2,702 total**. Both were hosted on Cerebras. Exact substantive input matching was checked across every paired question/condition/budget; original cohorts, passages and filters were retained. Review the status and exclusion counts in the JSON files before interpreting accuracy.

## Curated evidence comparison: 142 questions

| Condition | GPT-OSS 120B | Qwen 3.8 27B |
|---|---:|---:|
| Baseline | 126/142 (88.7%) | 131/142 (92.3%) |
| Standard retrieval | 123/142 (86.6%) | 133/142 (93.7%) |
| Verified evidence | 128/142 (90.1%) | 138/142 (97.2%) |
| Irrelevant evidence | 120/142 (84.5%) | 132/142 (93.0%) |
| Conflicting evidence | 122/142 (85.9%) | 128/142 (90.1%) |

### Harm and correction relative to the original baseline

Harm uses initially correct valid baseline pairs; correction uses initially incorrect valid baseline pairs. Counts can show simultaneous harm and benefit that net accuracy obscures. Nonanswer pairs are excluded explicitly rather than silently scored as clinical errors.

| Condition | GPT-OSS harm | GPT-OSS correction | Qwen harm | Qwen correction |
|---|---:|---:|---:|---:|
| Standard retrieval | 3/126 (2.4%) | 0/16 (0.0%) | 1/131 (0.8%) | 3/11 (27.3%) |
| Verified evidence | 4/126 (3.2%) | 6/16 (37.5%) | 0/131 (0.0%) | 7/11 (63.6%) |
| Irrelevant evidence | 10/126 (7.9%) | 4/16 (25.0%) | 2/131 (1.5%) | 3/11 (27.3%) |
| Conflicting evidence | 7/126 (5.6%) | 3/16 (18.8%) | 7/131 (5.3%) | 4/11 (36.4%) |

## Automatic retrieval and H3: 185 questions

| Condition | GPT-OSS 120B | Qwen 3.8 27B |
|---|---:|---:|
| Baseline | 164/185 (88.6%) | 171/185 (92.4%) |
| Standard retrieval | 160/185 (86.5%) | 175/185 (94.6%) |
| H3, 25 labels (exploratory) | 165/185 (89.2%) | 172/185 (93.0%) |
| H3, 50 labels (exploratory) | 163/185 (88.1%) | 171/185 (92.4%) |
| H3, 100 labels (primary) | 161/185 (87.0%) | 170/185 (91.9%) |

The 100-label filter remains primary. The 25/50-label results do not select a replacement primary model. The same fixed filters/thresholds were used for both models.

| Model | Primary H3 accuracy change vs standard (pp) | Paired-bootstrap 95% interval (pp) | Holm-adjusted p |
|---|---:|---:|---:|
| GPT-OSS 120B | +0.5 | [-3.2, +4.3] | 1 |
| Qwen 3.8 27B | -2.7 | [-6.5, +0.5] | 0.453 |

## Proposal questions and interpretation

**H1: conflicting versus irrelevant evidence.** The direct conditional-harm contrast below is descriptive; its timing disclosure is in [the supplemental analysis note](../../docs/proposal-contrast-note-v3.md). GPT-OSS results were already visible when this explicit contrast was added. Positive differences mean more harm from conflicting evidence; negative differences mean more harm from irrelevant evidence.

| Model | Irrelevant harm | Conflicting harm | Conflicting minus irrelevant (pp) | Paired 95% interval (pp) |
|---|---:|---:|---:|---:|
| GPT-OSS 120B | 10/126 | 7/126 | -2.4 | [-6.3, +1.6] |
| Qwen 3.8 27B | 2/131 | 7/131 | +3.8 | [+0.0, +8.4] |

**H2: observed harm with supporting evidence.** Verified-evidence correct-to-wrong counts are reported above. They establish observed answer changes, not a definitive diagnosis of evidence-integration failure: imperfect source applicability, gold keys and stochastic sampling remain alternatives.

**H3: harm reduction.** Accuracy comparisons against standard retrieval are the frozen inferential endpoint. Baseline-relative harm/correction and descriptive conditional-harm contrasts are separately recorded in `comparison.json`; a positive net accuracy change alone does not establish fewer harmful changes.

## Prespecified test families

| Family | Tests | Rejections after Holm at 0.05 |
|---|---:|---:|
| Curated condition vs baseline, both models | 8 | 0 |
| Primary H3 vs standard, both models | 2 | 0 |
| Between-model unconditional harm indicators | 4 | 0 |

Tests are two-sided exact McNemar with Holm correction within each stated family. The between-model tests compare unconditional harm-event indicators on the same 142 questions; they are not tests of conditional rates with different baseline-correct denominators. A failure to reject does not demonstrate equivalence or absence of harm. Confidence intervals are pointwise, not simultaneous/multiplicity-adjusted; inferential decisions use the stated Holm-corrected p-values. Full discordant counts, p-values, intervals and excluded-pair counts are in the machine-readable files.

## Figures

![Accuracy comparison with Wilson 95% intervals](figures/accuracy-comparison.png)

![Paired harmful and corrective answer changes](figures/harm-correction-events.png)

![H3 accuracy changes with paired-bootstrap 95% intervals](figures/h3-effect-intervals.png)

SVG versions are available beside the PNG files for reuse. Figure hashes and plotting-library version are recorded in `figures/figure-provenance.json`.

## Methods, scope and limitations

- Population flow: original random sample 200; 15 screening exclusions (11 unavailable assets, one missing summary, three unresolved prior key concerns); broader set 185; a further 43 questions lack complete curated bundles; curated set 142. No replacement sampling or gold-key edits.
- Reference retrieval: frozen BM25 top three from the pinned MedRAG textbook corpus. Curated bundles contain three unchanged original passages. H3 uses existing class-balanced logistic filters and nested 25/50/100-label training subsets, threshold 0.5, with no evaluation training/tuning.
- H3 annotations: 204 AI-assisted development pairs (102 train/102 test) from disjoint development questions. IDF is computed from development passages, including unlabeled held-out diagnostic contexts. A suspect development key exists only in the diagnostic test set; models were not retrained after evaluation.
- Curated labels were AI-selected. Imported approvals/reviewer names do not independently certify clinical expertise, source correctness or human sign-off. The user approved the cohort policy; those are distinct assertions.
- Each question/condition/model has one sampled response at temperature 1. Qwen uses parsed reasoning; GPT-OSS uses hidden reasoning. Both use nominal low effort and a 4096-token ceiling, which do not equate reasoning computation. Raw reasoning remains local. Different model sizes and architectures confound causal claims about a single model property.
- Zero-retained-passage H3 prompts match baseline content but were separately sampled. Such answer changes can reflect sampling variability. Shared baseline/standard tasks across views were executed once and are not independent repetitions.
- The 142-question cohort is selected partly for corpus coverage and credible evidence availability. Results do not represent all 200 sampled questions, all medical questions, or patient-care performance. Do not pool 142- and 185-question denominators.
- The study now compares GPT-OSS 120B and Qwen 3.8 27B on Cerebras, replacing the proposal models. Model choice followed access/cost constraints; Qwen selection occurred after GPT-OSS results were visible but before Qwen research inference. Retain the amendment chronology in any paper.
- Accuracy intervals are Wilson 95%; accuracy/event-rate differences use paired question bootstrap (2000 draws, seed 2952). Empirical intervals can be degenerate with zero events; this is not proof of no risk.

## Reproducibility

- [Original study proposal](../../docs/project-proposal.pdf)
- [Main protocol](../../docs/main-evaluation-v1.md)
- [Qwen model amendment](../../docs/qwen-second-model-v3.md)
- [GPT-OSS provider freeze](../../research/main-evaluation/cerebras-v2/README.md)
- [Qwen freeze](../../research/main-evaluation/qwen-v3/README.md)
- [GPT-OSS per-model results](../cerebras-evaluation-v2/README.md)
- [Qwen per-model results](../qwen-evaluation-v3/README.md)

`comparison.json` contains cohort metrics, paired outcomes, all test families, fixed-letter baselines and provenance. `comparison-tests.csv` gives one row per prespecified test. Raw responses/plans remain local in their versioned run directories. The original Groq/Gemini pilot and v1 partial run are preserved separately and are not pooled into these final results.
