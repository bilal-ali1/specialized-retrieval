# Final pilot evidence manifest v1

`pilot-annotations-final.csv` is the user-supplied final manifest, preserved byte for byte, including all secondary-review and adjudication columns. `freeze.json` records its SHA-256, question membership, and hashes of the original pilot split, frozen BM25 retrieval and indexed corpus.

The final scope is **9 questions, 27 approved bundles, 81 selected passage entries**. Original P07 (`medqa-us-train-06279`) has no rows in the submitted final CSV and is excluded from this experiment. No reason for its omission is inferred. The original ten-question split and canonical worksheets are retained unchanged. With five conditions and two providers, the final pilot contains **90 planned requests**.

## Provenance and interpretation

Approval and review claims are those supplied in the CSV. Some reviewer fields still explicitly identify AI selection and human review pending. They are not relabeled as verified human clinical review. Corpus-ID and metadata validation establish structural integrity, not clinical correctness.

An earlier eight-request baseline/standard-RAG pilot already took place. This commit freezes evidence before the new final-manifest run; it cannot establish that no model outputs were seen before evidence selection. No prior response files were inspected as part of this freeze. The original selection history remains in Git/local provenance.

## Prepare experimental inputs without inference

From the repository root, after restoring the original local corpus/splits/retrieval:

```bash
python3 scripts/prepare_frozen_pilot.py \
  --manifest research/pilot-evidence/v1/pilot-annotations-final.csv \
  --data-dir data \
  --output runs/pilot-evidence-v1-prepared
```

The command requires the manifest and freeze record to match committed bytes, verifies their source hashes and all passage IDs, and requires three distinct passages for every curated condition for each included question. It creates an isolated nine-question split, frozen standard retrieval, selected evidence and a full five-condition request plan. All supplied annotation metadata is retained in the evidence records. No model API is called.

The generated `provenance.json` records the full manifest commit, CSV hash, generated input hashes, plan hash and model settings. Keep that receipt with any later inference output. Full source passages and request payloads stay under git-ignored `runs/`.

Record the immutable Git version with:

```bash
git log -1 --format=%H -- research/pilot-evidence/v1/pilot-annotations-final.csv
```

Never amend this version based on model performance. A necessary correction requires a new manifest version, a documented reason and a separate run directory; retain the original version and results. Git history and hashes make subsequent changes detectable; they do not physically prevent edits or history rewriting.
