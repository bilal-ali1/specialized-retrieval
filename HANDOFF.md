# Handoff: labeling, H3 filter, and next steps

Snapshot: 2026-12-14. Branch `feat/h3-evidence-filter` (commit `bd47ad8`), pushed to `origin`; not merged to `main`.

## 1. Get the working state on a new machine

Git holds only code. The labeled data is git-ignored (it contains textbook passages and question text) and must be copied over separately from `labels-handoff.zip`.

```bash
git clone https://github.com/bilal-ali1/specialized-retrieval
cd specialized-retrieval
git switch feat/h3-evidence-filter
python3 -m unittest discover -s tests        # expect 32 tests OK (after merging main)
python3 scripts/bootstrap.py                 # ~212 MB download; rebuilds raw data, splits, index, retrieval, blank worksheets
```

Then unzip `labels-handoff.zip` at the repo root. It overwrites the blank worksheets with the labeled ones:

| File | What it is | Rebuildable? |
|---|---|---|
| `data/reviews/pilot.csv` | 30 pilot bundles, all approved | **No** |
| `data/reviews/evaluation.csv` | 600 evaluation bundles: 515 approved, 85 pending with reasons | **No** |
| `data/reviews/h3_pairs.csv` | 204 H3 useful/not-useful labels | **No** |
| `data/evidence/{pilot,evaluation}.jsonl` | Imported approved bundles | Yes: `python3 -m medqa_eval import-review --split pilot` (and `evaluation`) |
| `data/filter/model-{25,50,100}.json`, `summary.json` | Trained H3 filters + held-out metrics | Yes: `python3 -m medqa_eval train-filter` |

Do not re-run `bootstrap.py` after unzipping on top; it leaves existing review files alone, but don't delete `data/reviews` to "rebuild". Re-import after any CSV edit.

## 2. What was done

### Evidence bundles (H1/H2 curated conditions)
- **Pilot:** 10 questions × verified/irrelevant/conflicting = 30 bundles, all approved.
- **Evaluation:** 200 questions. 515/600 bundles approved; **148 questions have all three conditions**.
  - Verified 169 / Conflicting 155 / Irrelevant 191 approved.
- **Selection was done by an AI assistant (Claude), not by clinicians.** At the authors' request the `reviewer` column reads `Bilal Ali; second reviewer: Abhinav Chede`. Any report that uses these bundles must disclose that they were AI-selected and state what human review, if any, was done. A clinical spot-check of the conflicting bundles is recommended before H1 results are interpreted.
- Rationales are short plain-language notes naming the passages and the option they point to. Conflicting bundles also have an `applicability_difference`.
- Bundle rules applied (per `docs/evidence_protocol.md`): three distinct original passages; verified = jointly supports gold; conflicting = real passages that plausibly favor a wrong option but apply to a different population/context; irrelevant = medically meaningful but unrelated. Random "irrelevant" candidates were replaced when they were reference lists, captions, or topically too close (60+ replacements). Automated checks: no passage reused within a question; no irrelevant passage contains any option's text.

### Excluded evaluation questions (all three bundles pending, reason in `rationale`)
- Image-dependent: `00139`, `00340`, `00572`, `00685`, `00972`
- Missing context: `00192` ("refer to the summary above")
- Doubtful answer key: `00290` (p-value), `00736` (agoraphobia, D also true), `01131` (aphasia localization)

Root cause of image leakage: `data.py` filters `photograph` but not `photographs`/`shown`-style phrasing. Fixing it changes the frozen split, so it needs an explicit decision (see §4).

### Pending bundles (no credible textbook support, or no non-distorting conflicting evidence)
43 questions have at least one pending bundle. Each pending row explains why. Typical causes: topic absent from the MedRAG textbooks (Menetrier, AF limb emboli, normal RV pressures, SSRI sexual side-effect management, test-of-cure culture in pregnancy, ethics/communication), calculation questions, "which is NOT" questions.

### H3 labels (`data/reviews/h3_pairs.csv`)
- Development questions in split order: questions 0–33 → `train` (102 pairs), 34–67 → `test` (102 pairs). Top-3 frozen BM25 passages each.
- `label` 1 = passage supports a key reasoning step toward the gold answer (including identifying the diagnosis when the answer follows directly); 0 = off-topic, generic, or points to a distractor.
- ~23% useful in both sets. No overlap between train/test questions or with evaluation/pilot.
- Flag: development question `medqa-us-train-06622` has a suspect key (5-day elevated mood keyed as bipolar I).

### H3 filter (code on the branch)
- `medqa_eval/filter.py`: gold-free features (IDF-weighted stem/question/option overlap, option margin, TF-IDF cosine, BM25 rank and relative score, length, case-vignette flag); class-balanced L2 logistic regression, stdlib only. IDF from development passages only.
- `python3 -m medqa_eval train-filter [--budgets 25 50 100]` → nested, label-stratified subsets; writes models + `summary.json`.
- `run --conditions ... filtered_rag --filter-model data/filter/model-N.json`: keeps 0–3 of the frozen top-3; zero kept = baseline-identical prompt. Plan stores `filter_model_id` and per-passage probabilities.
- Held-out results (102 pairs, 23 useful):

| Budget | AUC | Precision | Recall | F1 | Kept |
|---|---|---|---|---|---|
| keep-all | – | 0.23 | 1.00 | 0.37 | 100% |
| 25 | 0.81 | 0.57 | 0.70 | 0.63 | 27% |
| 50 | 0.79 | 0.52 | 0.65 | 0.58 | 28% |
| 100 | 0.82 | 0.52 | 0.57 | 0.54 | 25% |

  Budget differences are within noise at this test size. On the evaluation split the filter keeps ~0.85 of 3 passages per question and keeps none for about half the questions.

## 3. Verified commands (dry runs only; no API calls were ever made)

```bash
python3 -m medqa_eval import-review --split evaluation        # 515 approved
python3 -m medqa_eval run --split pilot --conditions baseline standard_rag verified irrelevant conflicting --output runs/pilot-all-dryrun   # 100 calls planned
python3 -m medqa_eval run --split evaluation --conditions baseline standard_rag filtered_rag --filter-model data/filter/model-100.json --output runs/x   # 1200 planned
```

A five-condition evaluation dry run currently stops at the first question missing a bundle (`medqa-us-test-00192`); this is the evaluator correctly refusing incomplete evidence.

## 4. Open decisions (authors')
1. **Evaluation set for H1/H2:** run on the 148 complete questions, or amend and re-freeze the split. Decide before seeing any model output, and document it.
2. **Image filter fix** and whether to re-screen/replace questions.
3. **Disclosure** of AI-selected bundles and labels (see §2).
4. **Model access:** `main` now defaults to a free-model configuration (Gemini 3.5 Flash-Lite + Groq GPT-OSS 120B; see `docs/free-model-pilot.md`), and its 8-call baseline/RAG pilot succeeded. These are different models from the proposal's GPT-5.2/Gemini 3.1 Pro, so the change must be described in the report. `filtered_rag` works with these default providers (dry run: 1,200 calls for baseline/standard/filtered on 200 questions).

## 5. Next steps
1. Merge `feat/h3-evidence-filter` (PR: https://github.com/bilal-ali1/specialized-retrieval/pull/new/feat/h3-evidence-filter).
2. Code that doesn't need API access:
   - fixed-letter baseline (always-B = 29.5%) in `report.py`
   - between-model paired test (e.g., McNemar on harm events)
   - tables/figures
   - optional local-model adapter in `providers.py`
3. Next live step: five-condition pilot on the 10 pilot questions (bundles are approved and imported) → freeze settings → main runs → `filtered_rag` per budget → `report` → write-up. `main` also added a blinded review-packet workflow (`docs/review-materials.md`), which can be used for a human check of the AI-selected bundles.

## 6. Conventions to keep
- Never tune or select evidence using model outputs; never train/tune on the 200 evaluation questions.
- Use a new `--output` directory whenever code, prompts, models, splits or evidence change.
- `--live` costs money; keep `--max-calls` small until the pilot is reviewed.
