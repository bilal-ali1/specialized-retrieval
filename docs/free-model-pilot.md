# Free-model pilot: December 14, 2026

The preliminary pilot now defaults to `gemini-3.5-flash-lite` on the Gemini API and `openai/gpt-oss-120b` on Groq. These are different models from GPT-5.2 and Gemini 3.1 Pro in the proposal. Analyze each run separately and describe this change in the research report; results do not establish performance of the original pair. Historical reports and the original proposal are preserved unchanged.

## Configuration

| Provider | Default model | Local credential | Thinking/reasoning | Output ceiling |
|---|---|---|---|---|
| Gemini | `gemini-3.5-flash-lite` | `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) | `low` | 4,096 tokens |
| Groq | `openai/gpt-oss-120b` | `GROQ_API_KEY` | `low` | 4,096 tokens |

Both APIs receive the same research instruction, question, ordered choices and evidence text. Both use strict JSON schemas with a single `answer` letter. Groq uses Chat Completions with `include_reasoning=false`; its reasoning is not parsed as an answer. Truncations, refusals, blocks and malformed outputs receive separate statuses. No search/tool services are enabled. Parameter names do not imply matched computation; both providers' actual usage and returned model identifiers are retained for analysis.

All original question splits, source revisions, top-three retrievals, five conditions, evidence review rules and harm/correction definitions remain in use. Start with two questions from the separate pilot reserve under baseline and standard RAG (eight tasks). Review live parsing, token use and valid matched-pair coverage before expanding. Curated conditions still require human approval; availability of a free model does not validate evidence.

## Access and pacing

- Google lists free-tier text input/output for Flash-Lite, subject to project eligibility and limits. Obtain or reuse a key from [AI Studio](https://aistudio.google.com/apikey).
- Groq lists GPT-OSS 120B under its free-plan limits. Obtain a key from [Groq Console](https://console.groq.com/keys). Check your account's actual request and token limits; the daily token allowance may bind before the request allowance.
- The API does not provide a request flag that forces free-tier billing. Check the account/project tier before `--live`; a paid account may incur charges. The code does not upgrade billing, buy credits, or switch models automatically.
- Requests are serial with a default 30-second pause. Numeric `Retry-After` delays up to 60 seconds are respected. Recognized daily limits or longer delays stop the run; resume with the same command and `--retry-errors` after the limit resets. Successful answers are not repeated. A provider's quota definitions and actual limits may change.
- Use a fresh output directory for this configuration. Model IDs, source code and settings are fingerprinted so different experiments cannot silently share a run directory.

## Official sources checked for this implementation

- [Gemini 3.5 Flash-Lite model and pricing](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite)
- [Gemini thinking levels](https://aistudio.google.com/docs/thinking)
- [Groq GPT-OSS 120B](https://console.groq.com/docs/model/openai/gpt-oss-120b)
- [Groq strict structured outputs](https://console.groq.com/docs/structured-outputs)
- [Groq GPT-OSS reasoning controls](https://console.groq.com/docs/reasoning)
- [Groq free-plan limits](https://console.groq.com/docs/rate-limits)

Live availability is account-specific. Offline tests use mock responses and do not establish access or clinical performance.

## First live pilot

The [two-question baseline/RAG pilot](../reports/free-pilot-2026-12-14/README.md) completed with eight valid responses. The client now sends an application `User-Agent`: the first Groq request received an edge-service error 1010 with Python's default identifier, while an application identifier succeeded. The successful Gemini response from the initial run was carried forward after verifying its exact task ID; prompts, evidence and generation settings were unchanged. The original logs remain local, and published summaries exclude question and passage text.
