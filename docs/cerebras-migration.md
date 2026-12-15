# Cerebras host migration - preparation

The user confirmed Cerebras as the host for `gpt-oss-120b` after Groq Developer upgrades were unavailable in their account. The other model described as "Gemini 5.3 Flash" was subsequently reported as marked "Dedicated" in its dashboard. Its identity/shared access is unresolved; no replacement Gemini model has been selected or run.

`extensions/cerebras.py` provides an isolated request builder, credential loader, REST transport and answer parser. It uses the same benchmark instructions, unchanged passage text, strict answer schema, temperature 1, low reasoning and 4096-token ceiling, with Cerebras `reasoning_format=hidden`. Existing `medqa_eval` modules and v1 plan hashes are unchanged. The extension is not yet wired into the normal CLI or the frozen main executor.

API references checked December 15, 2026:

- [Cerebras chat completions](https://inference-docs.cerebras.ai/api-reference/chat-completions)
- [Structured outputs and shared GPT-OSS support](https://inference-docs.cerebras.ai/capabilities/structured-outputs)

Add `CEREBRAS_API_KEY` only to the local `.env`. The extension loads it literally and never overwrites an existing environment value. The standard v1 key checker does not recognize Cerebras; check presence without displaying it:

```bash
python3 -c 'from extensions.cerebras import load_key; import os; load_key(); print(bool(os.environ.get("CEREBRAS_API_KEY")))'
```

Remaining steps:

1. Confirm the Cerebras key is saved and shared GPT-OSS access is active; the key was absent at this preparation snapshot. Verify the paid quota before committing to a throughput target.
2. Resolve the exact second-model API ID and host. A "Dedicated" label alone does not establish affordable shared API access or identify the model. Gemini Flash, Flash-Lite and Z.ai GLM Flash are distinct model families/variants. Do not substitute one based on a similar display name.
3. Create a v2 provider/model amendment, retain the v1 freeze and all 16 saved responses, and retain the same cohort/evidence selection. Document the provider and any model/settings change before making v2 requests. Do not silently relabel or mix Groq observations into Cerebras results. Rerun the complete GPT-OSS side through Cerebras; any reuse of unchanged other-provider tasks needs explicit matching of full request/model identities and a provenance record.
4. Wire the extension into the versioned v2 planner/executor, add provider-specific quota pacing, and freeze code/config/input hashes. Start a bounded compatibility check, then resume the new plan. Existing v1 responses remain historical observations.

No Cerebras API requests have been made by this preparation. All 44 offline tests pass. Tests cover request settings, strict parsing, literal key handling and stopping on a daily quota error without exposing error-body contents.
