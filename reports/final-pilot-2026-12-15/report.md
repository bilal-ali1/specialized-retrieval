# Evaluation report

Split: pilot. Planned calls: 90.

| Provider | Model | Condition | Valid / planned | Correct | Valid accuracy |
|---|---|---|---:|---:|---:|
| gemini | gemini-3.5-flash-lite | baseline | 9 / 9 | 9 | 100.0% |
| gemini | gemini-3.5-flash-lite | standard_rag | 9 / 9 | 8 | 88.9% |
| gemini | gemini-3.5-flash-lite | verified | 9 / 9 | 9 | 100.0% |
| gemini | gemini-3.5-flash-lite | irrelevant | 9 / 9 | 9 | 100.0% |
| gemini | gemini-3.5-flash-lite | conflicting | 9 / 9 | 9 | 100.0% |
| groq | openai/gpt-oss-120b | baseline | 9 / 9 | 9 | 100.0% |
| groq | openai/gpt-oss-120b | standard_rag | 9 / 9 | 8 | 88.9% |
| groq | openai/gpt-oss-120b | verified | 9 / 9 | 9 | 100.0% |
| groq | openai/gpt-oss-120b | irrelevant | 9 / 9 | 9 | 100.0% |
| groq | openai/gpt-oss-120b | conflicting | 9 / 9 | 9 | 100.0% |

See summary.json for statuses, paired harm/correction rates and confidence intervals.

Harm/correction use valid matched pairs only; inspect excluded_pairs and status counts. API errors, refusals, blocks and malformed/truncated answers are never silently scored as clinical errors. Attempted accuracy with nonanswers counted incorrect is also provided. Wilson intervals for proportions; paired question bootstrap (2000 draws, seed 2952) for accuracy change.
