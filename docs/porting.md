# Repository migration

Prepared December 8, 2026. Original local work is preserved without modification.

## Included

- All pipeline source files and tests, unchanged from the existing implementation.
- Proposal (when present locally), evidence protocol, historical verification output, and status snapshot.
- All finished progress-report artifacts, including the PDF, PNG figures, text and diagnostic JSON.
- Pinned source/download, split, and index manifests; exact frozen question IDs.
- Portable report-generation script, local-data bootstrap, and offline CI.

## Recreated locally rather than published

- Downloaded MedQA question text and MedRAG textbook passages.
- SQLite BM25 index and retrieval bundles containing passage text.
- Review CSVs containing candidate passage excerpts. All prior rows were pending at migration; no approved annotations are lost by recreating these worksheets.
- Run plans containing question/passage text and raw response logs. The existing runs contain failed API calls and no valid predictions; their access blockers are documented in the status snapshot and progress report. Original local logs remain available in the original project directory.

## Never published

The local `.env` credentials, caches, temporary renderings and machine-specific paths. A credential-presence scan is performed against the staged content without printing secret values.

## Source history and future work

This is the first Git commit for work previously created outside a Git repository; no earlier commit history existed. Future clinical annotations and approved evidence need an explicit storage policy before committing material derived from copyrighted sources. Choose a project-code license separately if open-source reuse is intended.

At the December 8 migration, free-model alternatives had not yet been implemented. On December 14, the defaults changed to Gemini 3.5 Flash-Lite and GPT-OSS 120B through Groq; the original pair remains available explicitly. See [the model-change note](free-model-pilot.md). Historical report metrics remain unchanged until new experiments are actually run.
