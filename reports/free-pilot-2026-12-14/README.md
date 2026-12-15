# Free-model pilot: December 14, 2026

Two questions from the separate pilot reserve under baseline and standard RAG, evaluated by both models. All eight planned responses completed and passed strict answer parsing. This is an operational smoke test, not a benchmark estimate or test of the research hypotheses.

| Provider | Model | Condition | Correct / valid |
|---|---|---|---:|
| gemini | gemini-3.5-flash-lite | baseline | 2 / 2 |
| gemini | gemini-3.5-flash-lite | standard_rag | 1 / 2 |
| groq | openai/gpt-oss-120b | baseline | 2 / 2 |
| groq | openai/gpt-oss-120b | standard_rag | 2 / 2 |

The denominator is only two questions per model/condition. No conclusions about model superiority, medical competence or retrieval harm should be drawn. Harm/correction estimates and their coverage are included in `summary.json`; zero denominators are null. The curated conditions still require human evidence approval.

An initial Groq request was blocked by the edge service because of the default Python HTTP identifier. The client now sends an application User-Agent. One already successful Gemini response was retained after verifying an identical task ID; the remaining seven successful responses were collected in the corrected run. The original failure log is preserved locally.

The 22 offline tests pass, including verification of the Groq endpoint, authentication header, application identifier, strict schema, and parsing. Credentials and copyright-sensitive question/passage text are excluded from these published summaries.

See `usage.json` for token counts and `provenance.json` for the model/settings/source fingerprints. Actual charges were not verified; successful calls do not prove which billing tier an account uses.

Next: review all ten pilot questions, validate the three curated evidence conditions, then run the expanded pilot before the 200-question evaluation.

## Observed paired answer changes

| Provider | Initially correct | Correct to incorrect | Initially incorrect | Incorrect to correct |
|---|---:|---:|---:|---:|
| gemini | 2 | 1 | 0 | 0 |
| groq | 2 | 0 | 0 | 0 |

These are single sampled answers. They do not separate retrieval effects from generation variability. Inspect the changed-answer cases and the applicability of the frozen passages before attributing a failure to retrieval or evidence integration. Correction rates are undefined when there are no initially incorrect answers.
