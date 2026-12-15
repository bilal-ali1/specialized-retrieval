# When does specialized medical retrieval hurt?

A reproducible MedQA experiment comparing model predictions under baseline, standard BM25 retrieval, verified supporting evidence, irrelevant evidence, and conflicting or clinically inapplicable evidence.

The current implementation targets **GPT-5.2** and **Gemini 3.1 Pro**. Free-model alternatives were discussed but have not been implemented. No valid live model predictions have been collected. The status and reports describe the November 24, 2026 snapshot; this repository was prepared on December 8, 2026.

## What is included

- Python evaluation pipeline, REST API adapters, standardized prompts, strict parsing, resumable logs, and paired harm/correction metrics.
- Fourteen offline tests, including mocked provider responses and billing-error handling.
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
|   |-- providers.py             # OpenAI/Gemini requests, prompts, and response parsing
|   |-- runner.py                # Evaluation plans, execution, and resumable logs
|   |-- report.py                # Accuracy, paired harm/correction rates, and intervals
|   `-- common.py                # JSON, hashing, and file utilities
|-- tests/
|   `-- test_pipeline.py         # Offline pipeline checks with mocked API responses
|-- scripts/
|   |-- bootstrap.py             # Reconstruct local data, index, and review worksheets
|   `-- build_progress_report.py # Regenerate the historical PDF report
|-- data/
|   `-- manifests/               # Versioned source revisions, hashes, and frozen question IDs
|-- docs/
|   |-- project-proposal.pdf     # Original research proposal
|   |-- evidence_protocol.md     # Evidence definitions and clinical review procedure
|   |-- porting.md               # Migration scope and local-data storage policy
|   `-- archive/                 # Historical implementation notes and verification log
|-- reports/
|   `-- progress-2026-11-24/     # Progress report, graphs, captions, text, and audit data
|-- .github/workflows/tests.yml  # Automated offline checks
|-- .env.example                # Blank API-key configuration template
|-- .gitignore                  # Excludes credentials and generated research data
|-- .gitattributes              # Text/binary file handling
|-- STATUS.json                 # Historical project status snapshot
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

Copy `.env.example` to `.env` and fill the values locally if live API access is needed:

```bash
cp .env.example .env
python3 -m medqa_eval check-keys
```

Environment variables override `.env`. Never commit real credentials. The last access check found OpenAI credits exhausted and Gemini 3.1 Pro free-tier quota set to zero; current billing and access must be checked before live evaluation.

## Run a pilot

Generate an eight-task plan without API calls:

```bash
python3 -m medqa_eval run --split pilot --limit 2 --output runs/pilot-2
```

Only after billing/access is available, run that same plan:

```bash
python3 -m medqa_eval run --split pilot --limit 2 --output runs/pilot-2 --live --max-calls 8
python3 -m medqa_eval report --run-dir runs/pilot-2
```

`--live` makes billable API calls. A logical task may retry transient HTTP failures up to three times. Billing errors fail immediately. Resume with identical settings and the same output directory; use a new directory after changing code, prompts, models, splits, or evidence. Do not reuse old run plans after porting code to a new version.

The main baseline/RAG evaluation plans 800 responses. The five-condition matrix plans 2,000 responses. Do not infer clinical performance from successful offline tests or retrieval coverage.

## Curated evidence

Read [the evidence protocol](docs/evidence_protocol.md). Bootstrap creates `data/reviews/pilot.csv`, `evaluation.csv`, and `development.csv` with pending candidate bundles. Human reviewers must check authenticity, support, relevance, and applicability. Exactly three distinct original passages are required per approved bundle. Candidate lists are not validated labels.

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

- [Three-page progress report](reports/progress-2026-11-24/project-progress-report.pdf)
- [Progress graphs](reports/progress-2026-11-24/progress-graphs.png)
- [Milestone readiness](reports/progress-2026-11-24/milestone-readiness.png)
- [Copyable report text](reports/progress-2026-11-24/progress-report-text.txt)
- [Source and sampling manifests](data/manifests/)
- [Historical implementation notes](docs/archive/implementation-notes-2026-11-24.md)
- [Porting notes](docs/porting.md)

To regenerate the historical report from reconstructed data, install ReportLab in a separate environment and run `python3 scripts/build_progress_report.py`. Its date and live-access narrative are intentionally historical. The script creates the report and an intermediate readiness PDF; PNG exports require Poppler. This optional report dependency is not needed by the evaluation pipeline.

## Attribution and data rights

MedQA originates from [Jin et al.](https://github.com/jind11/MedQA); the pinned [four-option mirror](https://huggingface.co/datasets/GBaker/MedQA-USMLE-4-options) declares CC BY 4.0. The [MedRAG textbook corpus](https://huggingface.co/datasets/MedRAG/textbooks) contains underlying textbook material and does not declare an explicit dataset license in the preserved card. Confirm applicable rights before redistributing text; the repository therefore stores download instructions and metadata rather than corpus excerpts.

No license for this project's original code is selected by this migration. Dataset and upstream licenses remain separate from any license the authors later choose for their code.
