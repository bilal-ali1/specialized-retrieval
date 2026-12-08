# MedQA retrieval study: weeks 1-3

An executable starting point for the proposal's GPT-5.2 versus Gemini 3.1 Pro retrieval study. Python 3.10+ with SQLite FTS5; no pip dependencies. This is a research benchmark, not a clinical tool.

## What is ready

**Live pilot status (November 24, 2026):** Both configured keys can access their model metadata. Generation is blocked: OpenAI returns `credit_balance_exhausted` (no API credits), and Gemini reports a free-tier quota of zero for Gemini 3.1 Pro. Add [OpenAI API credits](https://platform.openai.com/settings/organization/billing/) and enable paid billing on the [Google AI Studio project](https://aistudio.google.com/). No valid live predictions or benchmark accuracy have been produced. Failed requests are retained in `runs/`. Billing is managed by the account owner.

After billing is active, resume with the final implementation's prepared plan:

```bash
python3 -m medqa_eval run --split pilot --limit 2 --output runs/ready-pilot-2 --live --max-calls 8
python3 -m medqa_eval report --run-dir runs/ready-pilot-2
```

- Downloaded all 10,178 training and 1,273 test questions from the English four-option MedQA mirror, with pinned revisions and SHA-256 provenance.
- Frozen 200 evaluation questions from test, 490 development questions from train, and a separate 10-question pilot reserve from train. Seed: 2952. Normalized exact question stems do not overlap across these sets. Conservative image-keyword screening is automatic; near-duplicate and image-dependence review still require human inspection.
- Downloaded all 18 MedRAG textbook files and indexed 125,847 passages using SQLite FTS5 BM25. Top three passages are frozen per question and shared between models.
- Implemented the OpenAI Responses API and Gemini generateContent adapters, strict answer parsing, rate-limit retries, resumable per-response logs, request-plan fingerprints, token-usage recording, accuracy, harm/correction rates and confidence intervals.
- Implemented all five evaluation conditions. The three curated conditions require approved review bundles before a run can start. Candidate passages are suggestions, not verified labels.
- Prepared review CSVs with original passages and a separate clinical-review rubric.

## Quick start

In Terminal:

```bash
cd '<repository-root>'
python3 -m unittest discover -s tests -v
python3 -m medqa_eval check-keys
```

Open `.env` in a text editor and paste each key after its equals sign. Environment variables take precedence over `.env`. Values are loaded as literal text, never executed. `.env` is excluded from version control. Never paste real keys into chat or commit them.

```dotenv
OPENAI_API_KEY=your-openai-key
GEMINI_API_KEY=your-gemini-key
```

Create a plan without making any API calls:

```bash
python3 -m medqa_eval run --split pilot --output runs/pilot
```

Run a two-question pilot for both models, baseline and standard RAG (8 new requests):

```bash
python3 -m medqa_eval run --split pilot --limit 2 --output runs/pilot-2 --live --max-calls 8
python3 -m medqa_eval report --run-dir runs/pilot-2
```

Run just OpenAI while waiting for the Gemini key (4 requests):

```bash
python3 -m medqa_eval run --split pilot --limit 2 --providers openai --output runs/openai-pilot-2 --live --max-calls 4
python3 -m medqa_eval report --run-dir runs/openai-pilot-2
```

The API runners default to dry run. `--live` makes billable calls. `--max-calls` caps new logical tasks per invocation; each task can have up to four HTTP attempts for transient errors, and timed-out requests may still be billed. Once credentials work, validate the pilot before starting the larger run. A high reasoning/thinking setting with 8,192 total output tokens is recorded for both providers; these controls do not imply equal computation. The OpenAI adapter omits temperature because reasoning modes restrict that parameter; Gemini uses 1.0.

Resume using the identical command and output directory. Existing answers, refusals and invalid outputs are not resampled. API errors stop the run immediately and can be retried explicitly with `--retry-errors`. A changed prompt, code, model, evidence or split requires a new output directory. Do not run two writers in one output directory. A hard crash may leave `.run.lock`; remove it only after confirming no evaluation process is active. Logs flush after every response.

Default models are the GPT-5.2 snapshot `gpt-5.2-2025-12-11` and `gemini-3.1-pro-preview`. Gemini is a preview alias, so exact version stability cannot be guaranteed; returned versions are logged. No automatic model substitution occurs. Model access and billing must be checked against each account. Overrides exist as `--openai-model` and `--gemini-model`, and are recorded in the plan.

## Rebuild the dataset and retrieval

The downloaded data and index already exist locally. To reproduce them:

```bash
python3 -m medqa_eval download
python3 -m medqa_eval prepare
python3 -m medqa_eval index
python3 -m medqa_eval retrieve --split pilot
python3 -m medqa_eval retrieve --split evaluation
python3 -m medqa_eval retrieve --split development
```

Artifacts:

| Location | Purpose |
|---|---|
| `data/source_manifest.json` | Pinned source URLs, revisions, file sizes and SHA-256 hashes |
| `data/split_manifest.json` | Split sizes, seed, exclusions and split hashes |
| `data/splits/*.jsonl` | Questions, options, gold letters, source row IDs and stem hashes |
| `data/index_manifest.json` | Corpus size, SQLite version, tokenizer and BM25 settings |
| `data/retrieval/*.jsonl` | Frozen top-three original passages and scores |
| `data/reviews/*.csv` | Human evidence-review worksheets; initial status is pending |
| `data/evidence/*.jsonl` | Only approved curated evidence bundles, after import |
| `runs/<name>/plan.json` | Exact provider requests, task fingerprints and run settings |
| `runs/<name>/responses.jsonl` | Append-only raw responses, parsed predictions, usage and statuses |
| `runs/<name>/summary.json` | Accuracy, coverage, pair transitions and intervals |

Retrieval uses stem plus all answer options, with no gold answer, rationale, or model prediction. Query terms are lowercased, deduplicated, stripped of the listed stopwords, and OR-combined. FTS5 indexes the corpus-provided title-plus-content text with `porter unicode61`, k1=1.2 and b=0.75. FTS5 returns negative BM25 scores; lower is better. Ties use passage ID. This is a reproducible baseline, not an exact reproduction of MedRAG's Lucene implementation. Original chunks are not rewritten or rechunked.

## Week 3: review and pilot curated conditions

Read `docs/evidence_protocol.md`. Start with `data/reviews/pilot.csv`; each row contains a question, options, gold label, and candidate original passages, without model predictions. Select exactly three original passage IDs separated by semicolons. Supporting and conflicting candidate pools come from top-12 BM25 results; irrelevant suggestions are seeded random passages and require clinical review. The same candidate pool is offered for supporting and conflicting evidence because retrieval rank alone cannot establish applicability. A reviewer may select any passage in the indexed corpus by ID. Do not approve a bundle unless all three passages satisfy the intended condition together.

Fill `reviewer`, `rationale`, `source_checked=yes`, and `status=approved`. Conflicting bundles also require `applicability_difference`. The importer verifies required fields and original passage IDs; it cannot verify clinical judgments. A second reviewer should adjudicate uncertain cases before approval.

```bash
python3 -m medqa_eval import-review --split pilot
python3 -m medqa_eval run --split pilot --conditions baseline standard_rag verified irrelevant conflicting --output runs/pilot-all
# After clinical review and successful dry run:
python3 -m medqa_eval run --split pilot --conditions baseline standard_rag verified irrelevant conflicting --output runs/pilot-all --live --max-calls 100
python3 -m medqa_eval report --run-dir runs/pilot-all
```

The ten-question, five-condition pilot uses 100 responses. For a smaller pilot, approve the first two pilot questions in all three curated conditions and add `--limit 2` to both run commands, using a fresh output directory and `--max-calls 20`.

Keep the 200 evaluation questions sealed from prompt tuning and filter training. The development pool is reserved for later passage-pair labeling and the 25/50/100-label filtering extension. Use only the separate pilot reserve for implementation adjustments. The uncurated evaluation matrix is 800 responses; the full matrix is 2,000 responses:

```bash
python3 -m medqa_eval run --split evaluation --output runs/evaluation-baseline-rag
# Once the pilot is satisfactory, add --live --max-calls 800 to that exact command.
```

## Interpretation and remaining work

Harm rate is correct-to-incorrect / initially correct, and correction rate is incorrect-to-correct / initially incorrect, evaluated on matched valid baseline/condition pairs. Zero denominators produce null, not zero. Accuracy change uses the same pairs. Wilson 95% intervals cover proportions; a paired question bootstrap with 2,000 draws and seed 2952 covers accuracy change. These are exploratory intervals, without multiplicity correction. No model-family significance test or filtering extension is implemented yet.

Reports include attempted, valid, missing and failure counts. Nonanswers have a separate accuracy measure that counts them incorrect; primary clinical harm analysis excludes invalid pairs and reports that exclusion. Always inspect coverage before interpreting results, since exclusions can bias comparisons. No live metrics are fabricated during dry runs.

Weeks 1-2 implementation and offline checks are complete. Live pilots, baseline/RAG measurements, human evidence validation and the week 3 consistency/plausibility pilot remain pending credentials and clinical review. Week 4's main experiment and weeks 5-7's classifier, expanded statistical analysis and paper are outside this starter implementation.

## Sources

- Proposal: “When Does Specialized Retrieval Hurt? Investigating Retrieval-Induced Errors in General-Purpose Medical Language Models,” research plan and timeline, pages 2-3.
- [Original MedQA repository and citation](https://github.com/jind11/MedQA).
- [MedQA four-option mirror](https://huggingface.co/datasets/GBaker/MedQA-USMLE-4-options), revision `0fb93dd23a7339b6dcd27e241cb9b5eca62d4d18`; mirror metadata declares CC BY 4.0. Attribute Jin et al. (2021) and the mirror.
- [MedRAG textbook corpus](https://huggingface.co/datasets/MedRAG/textbooks), revision `9c72838920a1323ffa867467d3f7aa7b36b0f994`. The dataset card does not declare an explicit license; underlying textbook rights remain relevant. Local research retrieval is prepared here; confirm rights before redistributing corpus text. Downloaded source README files are preserved.
- [SQLite FTS5 BM25](https://www.sqlite.org/fts5.html#the_bm25_function).
- [OpenAI GPT-5.2](https://developers.openai.com/api/docs/models/gpt-5.2) and [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs).
- [Gemini 3.1 Pro](https://aistudio.google.com/docs/models/gemini-3.1-pro-preview), [generateContent](https://aistudio.google.com/api-reference/generate-content), and [structured output](https://aistudio.google.com/docs/structured-output).

Documentation checked November 24, 2026. Account-specific model access is not established by documentation or offline tests.
