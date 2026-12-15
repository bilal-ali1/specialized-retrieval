# Frozen-evidence pilot results - December 15, 2026

Completed all **90 planned requests**, with 90 valid parsed answers and no saved API errors, refusals, truncations or missing responses. Each of nine questions was evaluated once per model and condition. The first two baseline requests were a technical access check; the remaining 88 requests resumed the same saved plan without resampling those answers. Calls were paced 30 seconds apart after the initial check.

| Condition | Gemini 3.5 Flash-Lite | GPT-OSS 120B through Groq |
|---|---:|---:|
| Baseline | 9/9 (100%) | 9/9 (100%) |
| Standard retrieval | 8/9 (88.9%) | 8/9 (88.9%) |
| Verified evidence | 9/9 (100%) | 9/9 (100%) |
| Irrelevant evidence | 9/9 (100%) | 9/9 (100%) |
| Conflicting evidence | 9/9 (100%) | 9/9 (100%) |

Standard retrieval changed one initially correct answer to an incorrect answer for each model, on different questions: Gemini on `medqa-us-train-06691` (D to A), Groq on `medqa-us-train-09874` (A to D). The observed harm rate is 1/9 (11.1%) per model, with a Wilson 95% interval of approximately 2.0%-43.5%. There were no correct-to-incorrect changes in the other conditions. Neither model made a baseline error, so the correction rate is undefined, not zero.

These nine pilot questions establish technical readiness and provide exploratory observations. They do not establish population accuracy, a model ranking, or general resistance to conflicting evidence. A score of 9/9 has a Wilson 95% interval of approximately 70.1%-100%; zero observed harm still has a nonzero upper confidence bound. Do not revise evidence to induce a desired effect. The H3 filtered-retrieval condition was outside this frozen five-condition pilot.

## Frozen evidence and audit

- Manifest version: `b3e9216d79780b810dfd17d1a094b27756e4599a`.
- Manifest SHA-256: `b5f17bc2a2c57511a24c9900aa7c1b8e46435d6ca34ff9ac59ce43a18f551729`.
- Plan ID: `823311f15abb66d6ee703a74b95fba77cb2856e84c0973f6f7a50e6c305dc5fa`.
- The source manifest, isolated split, retrieval, evidence and saved plan hashes were rechecked after inference. All 90 raw responses were independently reparsed and matched to their planned task, passage IDs and evidence hash. No duplicate tasks were found.
- Original P07 was absent from the submitted final manifest and remains excluded. Original canonical worksheets and the ten-question split remain unchanged.
- AI-selection and review assertions are retained as supplied. This run does not independently certify human clinical sign-off. An earlier eight-request baseline/retrieval pilot preceded this evidence freeze, as disclosed in the freeze record.

## Files

- `report.md`: generated accuracy table and scoring policy.
- `summary.json`: accuracy, confidence intervals and paired harm/correction statistics.
- `predictions.csv`: all 90 answers, keys, task IDs and measured response latencies; no question or passage text.
- `usage.json`: provider-reported token counts, returned model identifiers and latency summaries.
- `provenance.json`: frozen-manifest commit and hash, input/plan hashes, raw-response hash and completion verification.

The full request plan and raw responses remain local under `runs/pilot-evidence-v1-prepared/experiment/`. Do not overwrite or mix later model/settings/evidence versions into that directory.

Gemini reported 35,029 total tokens and Groq reported 40,612. Reasoning tokens are already part of output totals. Actual monetary charges and free-tier balances were not audited.
