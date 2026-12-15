# Research handoff - December 15, 2026

**Latest state:** Cerebras GPT-OSS v2 completed all 1,351 unique tasks, all valid. See `reports/cerebras-evaluation-v2/README.md`; freeze commit `6c45239`, local raw files `runs/main-evaluation-cerebras-v2/`. The complete GPT-OSS side was rerun through Cerebras; prior Groq responses were not mixed in. All v1 inputs and 16 responses remain intact. No inference process is currently running. Latest suite: 47 tests passing.

**Immediate next task:** resolve the exact second-model API ID and paid access. Google payment setup encountered `OR_BAOOC_15`; a model described as Gemini Flash in another dashboard was marked Dedicated, so no replacement has been assumed. Preserve the original Flash-Lite records. Freeze the second-model amendment before requests, then finish its evaluation and the full prespecified paired/multiplicity analyses. The older snapshot/roadmap below is retained as history; its "no main run"/16-task references are superseded by this update for the Cerebras side.

## Start here

Repo: https://github.com/bilal-ali1/specialized-retrieval, branch `main`.
Checkout: `/Users/bilalali/Documents/Codex/2026-11-24/loo/outputs/github-ready/medical-retrieval-study`.

Run `git status --short --branch` before editing. The pilot-results snapshot is `e65c888`; the screening draft, audit script/tests and updated handoff are included in the subsequent handoff commit. Check live Git state because this snapshot can become outdated. H3 is already merged. Screening decisions remain proposed despite being versioned.

**Current task:** the user approved the screening documents on December 15, 2026. The 142/185 cohorts, protocol and 2,702-request union are prepared in `research/main-evaluation/v1/` and `runs/main-evaluation-v1/`. Use `scripts/run_frozen_main.py` to verify/execute/resume the committed plan. Final cohort-aware analysis remains to implement; see `docs/main-evaluation-v1.md`. The roadmap below records the original sequence; screening adoption and input preparation are now complete.

Main freeze commit: `3fb3235`. The initial technical batch completed 16 valid tasks, covering one question across both providers and all conditions/budgets; 2,686 remain. No process is currently running at this snapshot. Resume with `python3 scripts/run_frozen_main.py --live --max-calls 20`; see `reports/main-evaluation-v1/`. The older private transfer archive predates the main run: also transfer `runs/main-evaluation-v1/` to preserve these new inputs, snapshots and raw responses. Latest suite: 40 tests passing.

## Completed and frozen

- Pinned datasets, BM25 retrieval, API adapters, curated-evidence review, H3 filtering and reports are implemented. Latest local suite: **37 passing tests**.
- Final pilot: **9 questions, 27 bundles, 90/90 valid responses**. Both models scored 9/9 at baseline and with verified/irrelevant/conflicting evidence; 8/9 with standard retrieval. Each model had one correct-to-wrong change, on different questions. This is exploratory; no baseline errors means correction rates are undefined.
- Models: Gemini `gemini-3.5-flash-lite`, Groq `openai/gpt-oss-120b`; thinking/reasoning `low`, temperature 1, output ceiling 4096. The proposal's model pair changed; disclose this.
- Final manifest: `research/pilot-evidence/v1/pilot-annotations-final.csv`, committed byte-for-byte at **`b3e9216d79780b810dfd17d1a094b27756e4599a`**. SHA-256: `b5f17bc2a2c57511a24c9900aa7c1b8e46435d6ca34ff9ac59ce43a18f551729`.
- P07 (`medqa-us-train-06279`) was omitted from that final CSV. Original ten-question pilot/canonical labels remain unchanged; final inference used isolated inputs. An earlier eight-request access pilot preceded the freeze; do not claim zero prior model exposure.

## Data to access

Paths are relative to the checkout unless absolute.

| Path | Purpose |
|---|---|
| `STATUS.json`, `docs/evidence_protocol.md` | Project status and condition definitions |
| `research/pilot-evidence/v1/` | Final CSV, freeze hashes and preparation receipt |
| `reports/final-pilot-2026-12-15/` | Results, 90 answer records, usage, intervals and audit |
| `runs/pilot-evidence-v1-prepared/` | Local isolated inputs, provenance, `experiment/plan.json` and raw `responses.jsonl`; preserve all |
| `data/splits/`, `data/manifests/` | Original 200 evaluation / 490 development / 10 pilot questions and frozen identities |
| `data/raw/`, `data/bm25.sqlite`, `data/retrieval/` | Pinned questions/textbooks, index and frozen retrieval |
| `data/reviews/evaluation.csv`, `data/evidence/evaluation.jsonl` | 600 decisions: 515 approved, 85 pending; 515 imported bundles |
| `data/reviews/h3_pairs.csv`, `data/filter/` | 204 development labels and trained 25/50/100-label filters |
| `research/evaluation-screening/draft-v1/` | Proposed cohort CSV, policy, hashes and 142/185 ID lists |
| `work/evaluation-cohort-review/index.html` | Local searchable questions, keys and screening decisions |

Local `data/raw`, `data/splits`, `data/retrieval` and `data/bm25.sqlite` point into `/Users/bilalali/Documents/Codex/2026-11-24/loo/outputs/medqa-retrieval-study/data`. Do not delete that source directory; copying the checkout alone does not transfer these symlink targets.

**New machine:** run `python3 scripts/bootstrap.py` to reconstruct pinned data, then restore the private transfer archive at the repository root. The current archive is `/Users/bilalali/Documents/Codex/2026-11-24/loo/research-handoff-2026-12-15.zip`; its checksum and inventory are in `research/handoff-transfer-2026-12-15.json`. It contains current review labels, evidence, H3 assets and the complete final-pilot run with raw responses. Transfer it separately; it is not on GitHub. Back up any existing local annotations before extracting. The older Downloads `labels-handoff.zip` lacks final-pilot responses. Restore labels after bootstrap; never replace edited labels with blank worksheets. The committed final CSV defines the nine-question pilot, not the canonical old 30 pilot decisions.

Configure `GEMINI_API_KEY` and `GROQ_API_KEY` only in local `.env`. `python3 -m medqa_eval check-keys --providers gemini groq` checks presence, not authentication. Never publish keys, full-text packets, source passages or raw request/response logs.

## Roadmap to completion

1. **Adopt cohort screening.** Review `research/evaluation-screening/draft-v1/README.md` and fill reviewer/adjudication fields in `cohort-review.csv`. Proposed flow: **200 - 15 screening exclusions = 185; 185 - 43 incomplete curated cases = 142**. Screening flags: 11 unavailable visuals/recordings, one missing summary, three prior unresolved key concerns. Six visual cases were inside the old 148 complete cases: `01143`, `01110`, `00397`, `00835`, `00794`, `00126` (prefix `medqa-us-test-`). Review these first. Sets remain **proposed, not frozen**. No replacement sampling or key changes are proposed; the asset policy applies even if textual clues might suffice.

2. **Review evidence/provenance and freeze the protocol.** Bundles and H3 labels were AI-selected. Some final-pilot metadata still states human review pending; preserve it and document actual human review, especially of conflicting evidence. Cohort approval is not clinical bundle approval. Adopt the same 142 questions across all five curated-comparison conditions; use the proposed 185-question set separately for automatic-retrieval/H3 comparisons. Decide hypotheses, H3 budgets/thresholds, primary outcomes, exclusions and statistical tests before main inference. Never train/tune on evaluation questions. H3's 102 train and 102 test pairs use disjoint development questions; review the prior suspect development key `medqa-us-train-06622` before new training. Commit final IDs, evidence/label snapshots, code/source hashes, model settings and analysis plan.

3. **Build isolated main inputs and dry-run.** Implement a main-cohort preparation step: `scripts/prepare_frozen_pilot.py` handles the pilot only. Use fresh directories containing adopted evaluation subsets, matching frozen retrieval and approved evidence. Validate membership, source hashes, completeness and disjointness. Proposed curated run: **142 × 5 × 2 = 1,420 requests**. Broader baseline/standard/H3 at one budget: **185 × 3 × 2 = 1,110 requests**. Reuse identical baseline/standard tasks across additional budgets where possible. Dry-run without `--live`; record Git versions and plan hashes before inference. Final counts depend on the adopted protocol.

4. **Run main inference.** Confirm access/quota, start with `--max-calls`, then resume the exact plan using explicit `--live` and existing 30-second pacing. Responses save incrementally; completed tasks are skipped. Preserve failures; use `--retry-errors` only after fixing the cause. Never resample valid answers. Changed code, evidence, models or settings require a new run directory.

5. **Analyze and finish the paper.** Run `python3 -m medqa_eval report --run-dir <run-directory>`, verify all responses against plans and recheck hashes. Report accuracy, correct-to-wrong harm, wrong-to-correct correction, exclusions/nonanswers, uncertainty, paired comparisons, tokens and latency. Implement prespecified tests missing from `report.py`. Produce cohort-flow, accuracy, harm/correction and H3 budget figures. Disclose AI labels, actual human review, missing assets, evidence-availability selection, passage-length differences, model changes and pilot size. Update progress/final reports, README and status; publish code and permitted result metadata while retaining raw text locally.

## Commands and safeguards

```bash
python3 -m unittest discover -s tests
python3 scripts/audit_evaluation_cohort.py --data-dir data \
  --output research/evaluation-screening/draft-v2 \
  --local-html work/evaluation-cohort-review-v2/index.html
python3 -m medqa_eval import-review --split evaluation
```

The audit requires fresh output paths. Back up edited labels before importing; import rebuilds evidence from current approvals. The stock 200-question curated run fails on missing bundles; prepare the adopted subset instead. Passing metadata checks does not certify clinical accuracy, and the three key concerns have not been independently adjudicated. The 142-question set is selected for evidence availability, so disclose its coverage limits. Exact stem disjointness does not rule out near-duplicates.

**Never select/relabel evidence or questions based on model performance.** Read `runs/main-evaluation-v1/progress.json` and current Git state for live progress; the original draft files retain their historical proposed status, while `research/main-evaluation/v1/` is the adopted freeze.
