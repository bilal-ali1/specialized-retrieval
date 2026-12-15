# Cerebras GPT-OSS evaluation v2

The user selected Cerebras after the Groq Developer upgrade was unavailable, tested the key successfully, and confirmed paid quota on December 15, 2026. This version reruns the entire GPT-OSS side through Cerebras. It does not relabel or reuse any Groq research responses.

The [v1 protocol](../../../docs/main-evaluation-v1.md), cohort membership, evidence selections, question/option text and prompts are retained. Gemini remains paused; its exact replacement model and paid billing have not been resolved. Treat this as a versioned GPT-OSS hosting deviation, not a completed two-model experiment.

| View | Requests |
|---|---:|
| 142 curated questions × 5 conditions | 710 |
| 185 broader questions × baseline/standard | 370 |
| Each of three H3 budgets | 185 |
| Reused baseline/standard overlaps | -284 |
| Unique Cerebras requests | **1,351** |

Model: `gpt-oss-120b`; endpoint `https://api.cerebras.ai/v1/chat/completions`. Temperature 1, reasoning low, 4096-token maximum, strict answer JSON schema. Cerebras `reasoning_format=hidden` replaces Groq's `include_reasoning=false`; reasoning still counts as output tokens. The v1 source core remains unchanged. Filter versions and thresholds remain fixed. Code, plan and task-map hashes are recorded in `freeze.json` before inference; task IDs are new for Cerebras, with an auditable mapping to parent inputs.

Local files: `runs/main-evaluation-cerebras-v2/plan.json`, `parent-task-map.json`, `execution-provenance.json`, `responses.jsonl`, `progress.json`. The preparation validates the original v1 freeze; every run validates frozen code and committed bytes, the plan/task map, and the unchanged parent inputs. A separate writer lock protects responses. Every response is flushed to disk and status is saved even when an API error stops the run.

```bash
# Verify without sending requests:
python3 scripts/cerebras_evaluation.py run
# Start a bounded batch:
python3 scripts/cerebras_evaluation.py run --live --max-calls 8
# Resume the full remaining plan:
python3 scripts/cerebras_evaluation.py run --live
```

Paid-quota operational pacing is sequential with at most one new request start per second (about 60 RPM). This should take approximately 25-45 minutes if the account quota and latency permit. HTTP backoff remains bounded; persistent API errors stop execution. Daily/credit errors stop without repeated retries. Resolve the cause before explicit `--retry-errors`. Valid answers are never resampled.

Keep v1 and its 16 responses intact. Do not pool all three H3 budgets in a generic union report; produce separate cohort/budget views. Record hosting differences in the write-up and defer two-model conclusions until the second model is resolved.
