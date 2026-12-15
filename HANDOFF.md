# Research handoff — December 15, 2026

The experiments and analysis are complete: **2,702/2,702 valid main responses**, 1,351 each for GPT-OSS 120B and Qwen 3.8 27B, both hosted on Cerebras. No inference process is running. The latest offline suite passed **54 tests**. None of the **14 prespecified tests** rejected after Holm correction; this is not evidence of equivalence.

For analysis and writing, use the dedicated [analysis handoff](docs/analysis-handoff.md).

Start with the [final comparison and three PNG/SVG figures](reports/two-model-comparison-v3/README.md), [GPT-OSS report](reports/cerebras-evaluation-v2/README.md), [Qwen report](reports/qwen-evaluation-v3/README.md), and [status](STATUS.json). Public prediction CSVs contain answer metadata; raw text and reasoning stay local.

## Frozen versions and interpretation

| Record | Commit |
|---|---|
| Original final pilot manifest, nine questions | `b3e9216d79780b810dfd17d1a094b27756e4599a` |
| Adopted main cohorts, inputs and protocol | `3fb32352838ffe94ecd6e59c9954fc6ec9612a2a` |
| Cerebras GPT-OSS model/provider amendment | `6c45239267537a537bcc1204a4c138146ab5e9c5` |
| Qwen second-model amendment | `6fa25bb591932102684b75c5a5cbef1d571703ec` |

Freeze records are in `research/main-evaluation/{v1,cerebras-v2,qwen-v3}/`. Preserve frozen `medqa_eval/` source bytes, evidence, plans and responses. Do not regenerate plans, change labels, or select exclusions after seeing performance. New experiments require a separate version. The generic CLI still has historical Gemini/Groq defaults; the current study uses versioned Cerebras scripts.

The original random evaluation sample was 200. Fifteen screening exclusions yield 185 automatic-retrieval/H3 questions; a further 43 lack complete curated bundles, leaving 142 for all five curated conditions. No replacement sampling or key edits occurred. The cohort policy was approved; this does not certify clinical evidence labels. The imported labels are AI-selected and independent expert review is not established.

The 100-label H3 filter remains primary; 25/50 labels are exploratory. Exact McNemar/Holm families contain 8 curated, 2 primary-H3 and 4 between-model unconditional-harm tests. Direct conflicting-versus-irrelevant conditional-harm contrasts were added descriptively after GPT-OSS results were visible: retain [the timing disclosure](docs/proposal-contrast-note-v3.md). Do not describe these as preregistered tests.

## Data access and transfer

Repository: https://github.com/bilal-ali1/specialized-retrieval, branch `main`. Current checkout: `/Users/bilalali/Documents/Codex/2026-11-24/loo/outputs/github-ready/medical-retrieval-study`.

| Local path | Contents |
|---|---|
| `data/splits/`, `data/manifests/` | Original 200 evaluation / 490 development / 10 pilot identities and source pins |
| `data/raw/`, `data/bm25.sqlite`, `data/retrieval/` | Downloaded questions/textbooks, BM25 index, frozen retrieval |
| `data/reviews/`, `data/evidence/` | Local full-text decisions and approved bundles |
| `data/filter/` | Frozen H3 labels, train/test partitions and 25/50/100-label models |
| `runs/pilot-evidence-v1-prepared/` | Final nine-question, 90-response pilot; separate from main analysis |
| `runs/main-evaluation-v1/` | Original inputs and 16 historical Gemini/Groq responses; not pooled |
| `runs/main-evaluation-cerebras-v2/` | GPT-OSS frozen plan, inputs, execution provenance and 1,351 responses |
| `runs/main-evaluation-qwen-v3/` | Qwen frozen plan, inputs, execution provenance and 1,351 responses |

Several `data/` paths are symlinks into `../../medqa-retrieval-study/data`; copying the checkout alone does not copy their targets. Preserve that source directory.

The private transfer archive is `/Users/bilalali/Documents/Codex/2026-11-24/loo/outputs/research-handoff-two-models-2026-12-15.zip`. Its inventory/checksums are in `research/handoff-transfer-two-models-2026-12-15.json`. It contains labels, evidence, H3 assets and frozen pilot/main runs including raw responses. It excludes credentials, corpus/index downloads and duplicate analysis views. Transfer separately and securely; do not upload it to GitHub. Older handoff archives predate these completed runs.

On a new machine, clone with Git line-ending conversion disabled (`git -c core.autocrlf=false clone ...`), reconstruct pinned sources/index using `python3 scripts/bootstrap.py`, back up existing annotations, then extract the private archive at the repository root. Restore labels after bootstrap and verify the inventory hashes. Keep the full Git history for freeze verification. Verification without API calls:

```bash
python3 -m unittest discover -s tests
python3 scripts/cerebras_evaluation.py run
python3 scripts/qwen_evaluation.py run
```

No API keys are required to read results or perform offline verification. Any newly authorized inference uses `CEREBRAS_API_KEY` in local `.env`; never share keys in Git or chat. The original Gemini/Groq pilot remains a separate historical experiment.

## Roadmap to completion

1. **Review the final results and methods.** Check paired counts, exclusions, fixed-letter baselines and limitations in `comparison.json` and the readable report. Retain the three prespecified test families and their null findings. The 142- and 185-question denominators must remain separate.
2. **Write the final paper/report.** Use the exported figures, frozen protocols and result tables. Discuss mixed H1 directions, observed verified-evidence errors without attributing a clinical mechanism, and lack of confirmed primary H3 benefit. Include uncertainty and avoid selecting an exploratory filter as primary. Explain the model/provider changes and Qwen selection after GPT-OSS results were visible.
3. **Address limitations and review feedback.** Disclose AI labels, missing assets, evidence-availability selection, unresolved prior key concerns, one stochastic sample per condition, unequal native reasoning computation, and separately sampled zero-passage H3 prompts. Exact stem disjointness does not exclude semantic near-duplicates. Additional expert adjudication or repeated inference would be a new study version, not a revision of this frozen analysis.
4. **Finalize delivery.** Review citations and provenance, proofread figures and the report, commit the final write-up and provide the private archive to authorized collaborators. No further inference is required for the current frozen comparison.

Report regeneration scripts protect existing outputs; use fresh destinations and preserve exports. See `scripts/report_*_evaluation.py`, `scripts/compare_models.py`, `scripts/write_comparison_report.py`, and `scripts/make_study_figures.py`. Recreating per-model reports can require fresh local analysis directories; existing committed reports are ready to use.
