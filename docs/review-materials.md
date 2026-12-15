# Pilot review materials

The review packet contains the ten pilot questions in their frozen order, dataset answer keys, 150 candidate entries, and 30 curated-condition decisions. Model answers, correctness flags and changed-answer labels are excluded. Twelve BM25 candidates per question are shown once in a shared pool for supporting/conflicting selection; three unrelated suggestions form a separate pool. No pool membership is a clinical label.

## Prepare a reading packet

After reconstructing the local data:

```bash
python3 scripts/prepare_review_packet.py --data-dir data --output-dir work/pilot-review
```

The standard-library command creates a searchable, standalone HTML reading packet, a compact annotation CSV, the original candidate text in JSON, and a provenance manifest. Add `--pdf` if ReportLab is installed to generate a printable reference packet. Existing output files are protected from accidental replacement.

An optional local Excel companion has four tabs: Decisions, Questions, Candidates and START.HERE. The Decisions tab holds the 30 annotations; source and clinical reference text are separated from editable entries. Native source hyperlinks point to pinned dataset files. The workbook was authored with the bundled spreadsheet runtime and is distributed locally with the packet, not committed with textbook excerpts.

## Review procedure

1. Screen each question for text-only answerability and a defensible gold key. The new plural-aware keyword flag identifies one pilot vignette referring to photographs; it does not automatically exclude the question or decide whether its text is sufficient. The original split remains unchanged.
2. Read complete candidate passages and original source context. Six candidate entries contain encoding/replacement-character flags. Resolve them against the original text before approving affected passages. The PDF displays unsupported/corrupted characters as `[U+XXXX]`; the HTML, JSON and workbook retain original corpus text.
3. Enter exactly three distinct original passage IDs per condition, separated by semicolons. If suggestions cannot form a credible bundle, search other original indexed passages or leave the decision pending/rejected. Do not fabricate or rewrite passages.
4. Record `status`, `reviewer`, `source_checked`, `rationale` with a source locator, and for conflicting evidence the exact `applicability_difference`. Have another reviewer inspect the pilot bundles; record second-reviewer and adjudication fields where applicable.
5. Save the Excel workbook or compact CSV and run the importer below. Import completeness and source-ID checks do not establish clinical correctness; approvals must come from human review.

## Validate returned annotations

```bash
python3 scripts/import_review_annotations.py --annotations work/pilot-review/pilot-review.xlsx --data-dir data
```

For CSV annotations, pass `pilot-annotations.csv` instead. XLSX input reads only the Decisions tab and preserves stable question/condition keys. The importer rejects duplicate/missing/unknown keys and approved bundles without the required metadata or original IDs. Original question text, choices, gold answers and candidate excerpts are always retained from the canonical worksheet, even if reference cells were edited. Second-reviewer and adjudication text are appended to the canonical reviewer and rationale fields.

The default operation writes `data/reviews/pilot.reviewed.csv` and does not change the canonical worksheet or evidence files. If an export already exists, use `--output` with a new filename. Once the annotations are ready to apply:

```bash
python3 scripts/import_review_annotations.py --annotations work/pilot-review/pilot-review.xlsx --data-dir data --output data/reviews/pilot.reviewed-final.csv --apply
```

`--apply` first saves a timestamped backup of `data/reviews/pilot.csv`, then updates it and imports approved bundles. Keep the 30-bundle matrix complete before requesting all five pilot conditions; missing approvals still block evaluation. This workflow does not alter the 200-question evaluation set or rerun any model automatically.

Full-text packets, annotation workbooks and reviewed CSVs remain local because they contain excerpts from the reference corpus. The repository stores the preparation/import scripts and protocol documentation.
