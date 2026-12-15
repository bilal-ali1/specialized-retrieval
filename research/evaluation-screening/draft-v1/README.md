# Proposed main evaluation population - draft v1

**For review, not frozen. No evaluation-model outputs were consulted and no evaluation inference was run.** This audit reads only the original split, review annotations and indexed corpus. Neither the original 200-question split nor its answer keys or evidence worksheets were changed.

## Recommendation

Use **142 questions** for the five-condition curated-evidence comparison, with exactly the same question IDs for baseline, standard retrieval, verified, irrelevant and conflicting conditions. Use the separately identified **185-question** screened population for broader automatic-retrieval/H3 comparisons, subject to the next protocol freeze. Apply the same screening policy to all models and conditions. Do not fill the shortfall by resampling.

| Population flow | Questions |
|---|---:|
| Original frozen random sample | 200 |
| Proposed screening exclusions | 15 |
| Broader screened population | 185 |
| Screen-eligible questions with incomplete curated bundles | 43 |
| Proposed complete curated comparison population | 142 |

The old figure of 148 measured **bundle availability**, not final text-only eligibility. Six of those 148 questions explicitly reference an unavailable visual or recording. Under the proposed consistent exclusion policy, 148 minus 6 equals 142. There are 52 questions with incomplete bundles in the original sample: nine are also screening exclusions; the remaining 43 account for the difference between 185 and 142. Do not conflate evidence availability with question validity.

## Proposed screening rules

1. Exclude any question explicitly referring to a displayed visual, recording, or indicated arrow that is not supplied in the frozen model input. Apply this rule even if textual clues might allow a guess. This is a conservative input-completeness policy, not a clinical assertion that every such question is impossible from text.
2. Exclude a question asking for a missing preceding summary. No attempt is made to decide whether other text happens to suffice.
3. Quarantine the three answer-key concerns already identified in the handoff. Do not declare those keys wrong, substitute a new answer, or resolve clinical ambiguity without an independent documented review.
4. For curated comparisons only, additionally exclude questions missing one or more approved three-passage bundles. Preserve pending reasons. No new evidence is selected to obtain a desired model effect.
5. Avoid blanket matches on `images`, `exhibit`, `below`, or a named diagnostic test: diplopia symptoms, clinical verbs, inline laboratory values and textually described ECG findings remain eligible under the asset screen. A passing screen does not establish that a key is clinically correct.

## Screening exclusions to review

| ID suffix | Flag | Already outside the 148 complete cases? |
|---|---|---|
| 00139 | Missing spinal-cord arrow visual | Yes |
| 00340 | Missing head CT | Yes |
| 00572 | Missing rash exhibit | Yes |
| 00685 | Missing lung-volume graph | Yes |
| 00972 | Missing cardiotocograph | Yes |
| 01143 | Missing pedigree chart | **No: newly removed** |
| 01110 | Missing biopsy photomicrograph | **No: newly removed** |
| 00397 | Missing blood-smear picture | **No: newly removed** |
| 00835 | Missing biopsy photomicrograph | **No: newly removed** |
| 00794 | Missing displayed cardiac examination | **No: newly removed** |
| 00126 | Missing head CT | **No: newly removed** |
| 00192 | Missing preceding summary | Yes |
| 00290 | Prior unresolved p-value/key concern | Yes |
| 00736 | Prior unresolved multiple-option concern | Yes |
| 01131 | Prior unresolved localization/key concern | Yes |

Every ID above has the prefix `medqa-us-test-`. Exact full IDs and proposed membership for all 200 questions are in `cohort-review.csv`.

## What the audit verified

- Exactly 600 distinct question/condition review rows: 515 marked approved and 85 pending.
- Every approved bundle passes required-metadata checks and resolves three distinct authentic corpus IDs. This does not certify the clinical meaning of the selections.
- The review question text, options and key match the frozen evaluation split.
- Evaluation, development and pilot question IDs and exact normalized stem hashes are disjoint. Near-duplicate or semantic overlap is not ruled out.
- The original source hashes are recorded in `summary.json`. No new inference or selection based on the completed pilot's performance is part of this screening policy.

Imported annotations were AI-selected according to the handoff. This audit does not independently certify human clinical review of the 515 bundles, and it is not a comprehensive medical audit of all answer keys. Those provenance limitations must remain in the protocol and report.

## Review and finalization

Start with the six newly excluded complete cases, then the nine pre-existing screening exclusions. Review `pending_bundle_reasons` for the 43 screen-eligible incomplete cases. For every decision you confirm or change, fill in `review_status`, `reviewer` and `adjudication` in the CSV; preserve the original proposed fields so the change is auditable. All review statuses initially remain pending.

A local searchable HTML packet at `work/evaluation-cohort-review/index.html` contains all 200 questions, keys, proposed decisions and imported pending reasons. It is not committed because it contains full question text. Search by ID or exclusion code. The versioned CSV contains IDs and review metadata, without full question or passage text.

After the policy and decisions are reviewed, produce a new final membership manifest with explicit adopted decisions and hashes before creating main experiment inputs. Do not silently regenerate the random split or use changed membership in an old run directory. Resolve H3 budgets/model settings in the separate protocol step before inference.

The 142-question population is selected partly for textbook coverage and the availability of credible conflicting evidence. It is not an unbiased substitute for the original random 200-question sample. Report its flow and coverage limits, and keep the broader 185-question automatic-retrieval results separate. Curated-label review remains a separate prerequisite; cohort approval is not bundle approval.

## Reproduce this draft

```bash
python3 scripts/audit_evaluation_cohort.py \
  --data-dir data \
  --output research/evaluation-screening/draft-v2 \
  --local-html work/evaluation-cohort-review-v2/index.html
```

New output paths are required to preserve any reviewer edits. Candidate ID files remain explicitly marked `proposed_not_frozen`.
