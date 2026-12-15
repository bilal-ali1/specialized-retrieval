# When does specialized medical retrieval hurt?

A reproducible MedQA experiment comparing model predictions under baseline, standard BM25 retrieval, verified supporting evidence, irrelevant evidence, and conflicting or clinically inapplicable evidence.

The current study compares **GPT-OSS 120B** (`gpt-oss-120b`) with **Qwen 3.8 27B** (`qwen-3.8-27b`), both through Cerebras paid shared inference. Adopted populations are 142 questions for curated evidence and 185 for automatic retrieval/H3. Each model has 1,351 unique tasks after reusing identical baseline/standard slots across views. See [the Qwen amendment](docs/qwen-second-model-v3.md) for model-selection timing and comparability limits.

The generic CLI retains its historical Gemini Flash-Lite/Groq defaults so frozen earlier experiments remain verifiable. The versioned scripts below implement the current study. Earlier pilot results and the November progress report are historical snapshots; do not pool them into the current two-model evaluation.

Both evaluations are complete: **2,702/2,702 valid responses**. Read the [final comparison and three figures](reports/two-model-comparison-v3/README.md), [GPT-OSS results](reports/cerebras-evaluation-v2/README.md), [Qwen results](reports/qwen-evaluation-v3/README.md), and [analysis handoff](docs/analysis-handoff.md), and [operational handoff](HANDOFF.md). None of the 14 prespecified tests rejected after Holm correction; this does not establish equivalence.

## What is included

- Python evaluation pipeline, REST API adapters, standardized prompts, strict parsing, resumable logs, and paired harm/correction metrics.
- Fifty-four offline tests, including provider adapters, quota/resume guards, source integrity, cohort screening, exact paired tests and multiplicity correction.
- Pinned download sources and reproducible sampling: 200 evaluation questions, 490 development questions, and 10 separate pilot questions.
- BM25 index builder for 125,847 passages from 18 MedRAG textbooks.
- Human evidence-review workflow and definitions.
- Original proposal, progress report, graphs, audit data, and historical implementation notes.

Downloaded question text, textbook passages, the index, review worksheets containing passages, provider request/response logs, and credentials are kept local. The setup script reconstructs the dataset and worksheets from pinned sources. The question-ID manifest preserves the exact frozen samples without embedding question text.

## File structure

```text
specialized-retrieval/
|-- medqa_eval/                  # Evaluation pipeline (Python standard library)
|   |-- __main__.py              # Command-line entry point
|   |-- data.py                  # Pinned downloads and reproducible question splits
|   |-- retrieval.py             # BM25 index construction and top-three retrieval
|   |-- evidence.py              # Candidate worksheets and approved evidence import
|   |-- filter.py                # Frozen low-label H3 logistic filters
|   |-- providers.py             # Gemini/Groq/OpenAI requests, prompts, and parsing
|   |-- runner.py                # Evaluation plans, execution, and resumable logs
|   |-- report.py                # Accuracy, paired harm/correction rates, and intervals
|   `-- common.py                # JSON, hashing, and file utilities
|-- extensions/
|   |-- cerebras.py              # Frozen GPT-OSS transport
|   |-- qwen.py                  # Qwen transport with parsed reasoning
|   `-- frozen_execution.py      # Verified, paced, resumable extension execution
|-- tests/
|   `-- test_*.py                # Offline pipeline, provider, freeze and statistics checks
|-- scripts/
|   |-- bootstrap.py             # Reconstruct local data, index, and review worksheets
|   |-- build_progress_report.py # Regenerate the historical PDF report
|   |-- prepare_review_packet.py # Readable HTML/PDF packet and compact annotation CSV
|   |-- import_review_annotations.py # Validate returned XLSX/CSV and preserve source text
|   |-- audit_evaluation_cohort.py # Text-only eligibility and evidence availability audit
|   |-- prepare_main_evaluation.py # Frozen parent cohorts and deduplicated plans
|   |-- cerebras_evaluation.py   # GPT-OSS v2 preparation, verification and execution
|   |-- qwen_evaluation.py       # Qwen v3 preparation, verification and execution
|   |-- report_*_evaluation.py   # Complete-run, cohort-aware model reports
|   |-- compare_models.py        # Prespecified paired tests and descriptive contrasts
|   |-- make_study_figures.py    # Standalone PNG/SVG research figures
|   `-- package_local_handoff.py # Private label/raw-log transfer archive
|-- research/
|   |-- pilot-evidence/v1/       # Final pilot CSV and freeze
|   |-- evaluation-screening/    # Original screening proposal and exclusion audit
|   `-- main-evaluation/         # Adopted cohorts, model amendments and freeze hashes
|-- data/
|   `-- manifests/               # Versioned source revisions, hashes, and frozen question IDs
|-- docs/
|   |-- project-proposal.pdf     # Original research proposal
|   |-- evidence_protocol.md     # Evidence definitions and clinical review procedure
|   |-- porting.md               # Migration scope and local-data storage policy
|   `-- archive/                 # Historical implementation notes and verification log
|-- reports/
|   |-- progress-2026-11-24/     # Historical progress report and graphs
|   |-- cerebras-evaluation-v2/  # Completed GPT-OSS main results
|   |-- qwen-evaluation-v3/      # Completed Qwen main results
|   `-- two-model-comparison-v3/ # Final paired-model analysis and figures
|-- .github/workflows/tests.yml  # Automated offline checks
|-- .env.example                # Blank API-key configuration template
|-- .gitignore                  # Excludes credentials and generated research data
|-- .gitattributes              # Text/binary file handling
|-- requirements-figures.txt     # Optional Matplotlib dependency; not needed for inference
|-- STATUS.json                 # Current configuration and historical progress snapshot
`-- README.md                   # Project overview and usage
```

Local setup and evaluation also create the following **Git-ignored** paths:

```text
data/raw/           # Downloaded MedQA questions and textbook corpus
data/splits/        # Evaluation, development, and pilot question files
data/bm25.sqlite    # Searchable reference index
data/retrieval/     # Frozen top-three passages for each question
data/reviews/       # Human review CSVs containing candidate passages
data/evidence/      # Imported, approved curated evidence bundles
runs/<run-name>/    # Request plan, response logs, and evaluation summaries
.env                # Real API keys, stored locally
```

## Setup

Use Python 3.10 or newer with SQLite FTS5. The evaluation pipeline uses only the Python standard library.

From the repository root:

```bash
python3 -m unittest discover -s tests -v
python3 scripts/bootstrap.py
```

Bootstrap downloads roughly 212 MB of textbook source files plus MedQA and creates the local index. Allow additional disk space for the index and generated worksheets. It makes no model API calls and requires no API keys. It checks reconstructed question IDs against the committed manifest and leaves existing split and review files in place. For a fresh rebuild, use a new checkout rather than removing reviewed work.

For the current study, restore the private frozen run/label archive as described in [HANDOFF.md](HANDOFF.md), then configure `CEREBRAS_API_KEY` in local `.env`. Do not regenerate frozen inputs or send new requests just to reproduce the analysis. Verification-only commands:

```bash
python3 scripts/cerebras_evaluation.py run
python3 scripts/qwen_evaluation.py run
```

Each script requires an explicit `--live` for inference and skips completed tasks. Cohort/plan/code hashes are checked before execution. Optional figures require `pip install -r requirements-figures.txt` in a separate report environment. Full raw responses, including Qwen's parsed reasoning, remain local.

### Historical generic pilot setup

If `.env` does not exist yet, copy `.env.example` to `.env`. Fill `GEMINI_API_KEY` and `GROQ_API_KEY` locally; `OPENAI_API_KEY` is optional and is not used by the default pilot:

```bash
test -f .env || cp .env.example .env
python3 -m medqa_eval check-keys
```

Get a Gemini key from [Google AI Studio](https://aistudio.google.com/apikey) and a Groq key from [Groq Console](https://console.groq.com/keys). An existing Gemini key can be reused if its project has quota for Flash-Lite. Environment variables override `.env`. Never commit real credentials. `check-keys` checks presence, not authentication or quota. Use `check-keys --providers openai` for the optional OpenAI credential.

## Run a pilot

From the repository root, after bootstrap and local key setup, generate an eight-task plan without API calls. The default providers are **only Gemini and Groq**:

```bash
python3 -m medqa_eval run --split pilot --limit 2 --output runs/free-pilot-2
```

After confirming free-tier access on both accounts, run that same plan (two questions x two conditions x two models):

```bash
python3 -m medqa_eval run --split pilot --limit 2 --output runs/free-pilot-2 --live --max-calls 8
python3 -m medqa_eval report --run-dir runs/free-pilot-2
```

`--live` sends API requests and may incur costs according to the account's tier. Default settings are 4,096 total output/reasoning tokens, low Gemini thinking, low Groq reasoning effort, and 30 seconds between tasks. Equal names or token ceilings do not imply equal reasoning compute. The two models receive identical question/evidence text and strict answer schemas; no built-in web search or tools are enabled. Pacing is configurable with `--pause` (0-60 seconds). It reduces request bursts but does not guarantee compliance with every token or daily quota.

A logical task may retry transient HTTP failures up to three times. Numeric `Retry-After` delays up to 60 seconds are respected; longer delays and recognized daily-quota failures stop the run rather than repeatedly consuming requests. Billing errors also fail immediately. To resume an API error after quota resets, repeat the identical command with `--retry-errors`. Valid, refused and malformed outputs are not resampled. Both keys are checked before the first model call; an optional OpenAI key is never required for this pair.

Resume with identical settings and the same output directory; use a new directory after changing code, prompts, models, splits, or evidence. Do not reuse old paid-model run directories for the new pair. Requested model IDs, returned model versions when supplied, usage, settings and response statuses are recorded. Reports identify both provider and model.

For the original unscreened 200-question split, these generic commands plan 800 baseline/RAG or 2,000 five-condition responses. The adopted current study uses the 142/185 subsets and versioned plans instead. Do not infer clinical performance from successful offline tests or retrieval coverage.

### Optional original model comparison

The original proposal targeted GPT-5.2 and Gemini 3.1 Pro. To select that pair explicitly with its original high-reasoning settings and output ceiling:

```bash
python3 -m medqa_eval run --split pilot --limit 2 --providers openai gemini --gemini-model gemini-3.1-pro-preview --gemini-thinking high --openai-reasoning high --max-output-tokens 8192 --output runs/original-pilot-2
```

This remains a dry run unless `--live` is added, and that pair needs separate model access/billing. The OpenAI snapshot defaults to `gpt-5.2-2025-12-11`; Groq's `openai/` model namespace does not route requests through the OpenAI API. See [the model-change note](docs/free-model-pilot.md) for interpretation and account-limit guidance.

## Curated evidence

Read [the evidence protocol](docs/evidence_protocol.md). Bootstrap creates `data/reviews/pilot.csv`, `evaluation.csv`, and `development.csv` with pending candidate bundles. Human reviewers must check authenticity, support, relevance, and applicability. Exactly three distinct original passages are required per approved bundle. Candidate lists are not validated labels.

Use [the review-materials workflow](docs/review-materials.md) to prepare a readable packet and import reviewed XLSX/CSV annotations. It preserves original source text and flags image-reference wording and corrupted source characters for human inspection.

```bash
python3 -m medqa_eval import-review --split pilot
python3 -m medqa_eval run --split pilot --conditions baseline standard_rag verified irrelevant conflicting --output runs/pilot-all
```

The dry run rejects missing curated bundles. Evidence selection must remain independent of model outcomes. Tune only on the pilot reserve; keep the 200 evaluation questions out of prompt tuning and filter training.

## Low-label evidence filter (H3)

Label development-set question–passage pairs in `data/reviews/h3_pairs.csv` (columns: `set` = train/test, `question_id`, `rank`, `passage_id`, `label` = 1 useful / 0 not, `reviewer`, `rationale`). Train and test pairs must come from different development questions. Then:

```bash
python3 -m medqa_eval train-filter --budgets 25 50 100
python3 -m medqa_eval run --split evaluation --conditions baseline standard_rag filtered_rag --filter-model data/filter/model-100.json --output runs/filtered-100
```

`train-filter` fits a class-balanced logistic regression (standard library only) on nested, label-stratified 25/50/100-pair subsets and scores the held-out test pairs in `data/filter/summary.json`. Features use lexical/IDF overlap with the stem and options, TF-IDF cosine, BM25 rank and score, passage length and a case-vignette flag; they never use the gold answer, and IDF comes from development passages only. `filtered_rag` keeps 0–3 of the same frozen top-3 passages; when none pass, the prompt is identical to baseline. The plan records the filter model ID and per-passage probabilities.

## Reports and provenance

- [Qwen replacement second-model freeze](research/main-evaluation/qwen-v3/README.md)
- [Completed Cerebras GPT-OSS evaluation: 1,351 valid responses](reports/cerebras-evaluation-v2/README.md)
- [Cerebras GPT-OSS provider-versioned evaluation](research/main-evaluation/cerebras-v2/README.md)
- [Main evaluation progress and resume instructions](reports/main-evaluation-v1/README.md)
- [Main evaluation freeze and execution instructions](research/main-evaluation/v1/README.md)
- [Current handoff, data access and roadmap](HANDOFF.md)
- [Proposed main evaluation screening and cohorts](research/evaluation-screening/draft-v1/README.md)
- [Completed frozen-evidence pilot: 90 valid responses](reports/final-pilot-2026-12-15/README.md)
- [Final pilot evidence manifest and freeze protocol](research/pilot-evidence/v1/README.md)
- [Free-model pilot results and usage](reports/free-pilot-2026-12-14/README.md)
- [Three-page progress report](reports/progress-2026-11-24/project-progress-report.pdf)
- [Progress graphs](reports/progress-2026-11-24/progress-graphs.png)
- [Milestone readiness](reports/progress-2026-11-24/milestone-readiness.png)
- [Copyable report text](reports/progress-2026-11-24/progress-report-text.txt)
- [Source and sampling manifests](data/manifests/)
- [Historical implementation notes](docs/archive/implementation-notes-2026-11-24.md)
- [Porting notes](docs/porting.md)
- [Free-model pilot configuration and protocol change](docs/free-model-pilot.md)

To regenerate the historical report from reconstructed data, install ReportLab in a separate environment and run `python3 scripts/build_progress_report.py`. Its date and live-access narrative are intentionally historical. The script creates the report and an intermediate readiness PDF; PNG exports require Poppler. This optional report dependency is not needed by the evaluation pipeline.

## Attribution and data rights

MedQA originates from [Jin et al.](https://github.com/jind11/MedQA); the pinned [four-option mirror](https://huggingface.co/datasets/GBaker/MedQA-USMLE-4-options) declares CC BY 4.0. The [MedRAG textbook corpus](https://huggingface.co/datasets/MedRAG/textbooks) contains underlying textbook material and does not declare an explicit dataset license in the preserved card. Confirm applicable rights before redistributing text; the repository therefore stores download instructions and metadata rather than corpus excerpts.

No license for this project's original code is selected by this migration. Dataset and upstream licenses remain separate from any license the authors later choose for their code.
