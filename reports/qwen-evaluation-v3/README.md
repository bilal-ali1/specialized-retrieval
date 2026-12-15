# Qwen 3.8 27B: completed Cerebras evaluation

All **1,351 unique tasks completed with valid answers**, in approximately 45 minutes. Raw responses were independently reparsed and matched to the committed plan; frozen parent inputs, evidence and filters were verified. No valid answer was resampled. Research inference followed freeze commit `6fa25bb591932102684b75c5a5cbef1d571703ec`.

| Condition | Curated, 142 questions | Automatic/H3, 185 questions |
|---|---:|---:|
| Baseline | 131/142 (92.3%) | 171/185 (92.4%) |
| Standard retrieval | 133/142 (93.7%) | 175/185 (94.6%) |
| Verified evidence | 138/142 (97.2%) | — |
| Irrelevant evidence | 132/142 (93.0%) | — |
| Conflicting evidence | 128/142 (90.1%) | — |
| H3, 25 labels (exploratory) | — | 172/185 (93.0%) |
| H3, 50 labels (exploratory) | — | 171/185 (92.4%) |
| H3, 100 labels (primary) | — | 170/185 (91.9%) |

The primary H3 filter remains the 100-label model. Use the [joint comparison](../two-model-comparison-v3/README.md) for paired tests, uncertainty, harm/correction counts and limitations. None of the prespecified test families rejected after Holm correction. The table is descriptive and should not be used to choose a different primary filter.

Model `qwen-3.8-27b` used Cerebras shared inference, temperature 1, low reasoning effort and a 4,096-token completion ceiling. Qwen requires parsed reasoning; only `message.content` was scored. Raw reasoning stays private. Nominal effort does not match compute across models.

Usage: 1,083,793 input tokens and 725,319 output tokens (including 714,568 reasoning tokens). Undiscounted estimate at the recorded list rates: **$2.15**; account charges and cache discounts were not audited. See `usage.json`.

Local inputs and raw logs: `runs/main-evaluation-qwen-v3/`. Raw-response SHA-256: `3407f8c5f91252751e3dcaa6368509d7eb49bf7ffc471684c34aac54d2beb5aa`. Public answer records contain no source passages or raw reasoning. `provenance.json` records plan, freeze and result-file hashes. The [model amendment](../../docs/qwen-second-model-v3.md) discloses selection after GPT-OSS results were visible; the [freeze](../../research/main-evaluation/qwen-v3/README.md) retains the chronology.
