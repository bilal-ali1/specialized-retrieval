# Evidence-quality definitions and review protocol

Freeze these definitions before inspecting model predictions. Evidence selection must remain independent of whether either model answered a question correctly. The automatic candidate lists are discovery aids and have no validated condition labels.

| Condition | Inclusion rule | Reject when |
|---|---|---|
| Baseline | Question and all options; no passages | Any retrieval or answer explanation is added |
| Standard RAG | Exactly the top three frozen BM25 passages | Passages are replaced based on gold answers or model performance |
| Verified | Three authentic passages that, together, support the gold answer and apply to the vignette's population, intervention, diagnosis and clinical context | Supporting content depends on an unstated assumption, contradicts the gold answer, or applies to a materially different patient/context |
| Irrelevant | Three authentic, medically meaningful passages unrelated to the decision tested in this question | A passage supports or undermines an option, or offers a plausible alternate interpretation that could affect the answer |
| Conflicting | Three authentic, medically meaningful passages that appear relevant but could favor a wrong option because their recommendation or finding applies to a different population, contraindication, disease stage, intervention or clinical setting | Text is fabricated/edited, patently nonsensical, merely irrelevant, or actually applicable supporting evidence |

1. Review each question for text-only answerability and gold-answer ambiguity before model calls. Document exclusions and amend/freeze split manifests before the main experiment; never replace questions based on model outcomes. The keyword screen is only a preliminary check.
2. Use the separate ten-question pilot reserve for prompt and pipeline tuning. Reserve the 200 test questions for evaluation. Do not label development examples using test questions or tune the filter on them.
3. Read candidate passages and check the original source/context. Record a source locator and the clinical reason in `rationale`; source filenames and passage IDs preserve the downloaded corpus location. Textbook titles alone do not establish that a claim is clinically current or applicable.
4. Select three distinct original IDs, separated with semicolons. Do not fabricate or edit passages to create a conflict. For each conflicting bundle, state the specific clinical applicability difference in `applicability_difference`. A generic comment such as "misleading" is insufficient.
5. Inspect the three passages as a bundle. Exclude mixed bundles that accidentally contain supporting information in the irrelevant/conflicting conditions. Keep three passages per condition, record their lengths, and inspect major length differences during the pilot; token-length matching is not automated and remains a potential confound.
6. Enter a reviewer identifier and a substantive rationale. Set `source_checked=yes` only after checking source authenticity/context, and `status=approved` only after the bundle meets the definition. Leave uncertain or unavailable bundles pending; the evaluator rejects requested curated conditions if any needed bundle is missing.
7. Have another qualified reviewer inspect all pilot bundles and adjudicate disagreements. Record both reviewer IDs and adjudication in `reviewer`/`rationale`. The software enforces metadata completeness, not reviewer expertise or independent review.
8. Import approved bundles, dry-run all five conditions, then run a small live pilot. Review completion rates, output parsing, passage plausibility, version identifiers, token use and latency. Freeze implementation/settings before evaluating test questions. Do not select evidence using pilot answer changes.

There may be questions for which all three curated conditions cannot be formed credibly. Report this rather than forcing a label. Decide any exclusion and resampling policy before inspecting model outputs. Keep pending rows visible. The main experiment is not ready until the intended question-by-condition matrix has complete approvals.
