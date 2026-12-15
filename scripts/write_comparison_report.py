"""Write the readable comparison tables and interpretation limits from verified result JSON."""
import argparse
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from medqa_eval.common import file_hash, write_json


def pct(value):
    return 'undefined' if value is None else f'{value:.1%}'


def pp(value):
    return 'undefined' if value is None else f'{value*100:+.1f}'


def interval(values):
    return 'undefined' if values is None else f'[{values[0]*100:+.1f}, {values[1]*100:+.1f}]'


def score(row):
    return f"{row['correct']}/{row['valid']} ({pct(row['accuracy'])})"


def generate(output):
    data = json.loads((output / 'comparison.json').read_text())
    if (output / 'README.md').exists():
        raise ValueError('Readable report exists; preserve prior exports')
    gpt, qwen = data['models']; names = {gpt: 'GPT-OSS 120B', qwen: 'Qwen 3.8 27B'}
    conditions = {'baseline': 'Baseline', 'standard_rag': 'Standard retrieval', 'verified': 'Verified evidence',
                  'irrelevant': 'Irrelevant evidence', 'conflicting': 'Conflicting evidence'}
    lines = ['# Two-model evaluation: GPT-OSS 120B versus Qwen 3.8 27B', '',
             'Both model evaluations are complete: **1,351 unique requests per model; 2,702 total**. '
             'Both were hosted on Cerebras. Exact substantive input matching was checked across every paired question/condition/budget; original cohorts, passages and filters were retained. '
             'Review the status and exclusion counts in the JSON files before interpreting accuracy.', '',
             '## Curated evidence comparison: 142 questions', '',
             '| Condition | GPT-OSS 120B | Qwen 3.8 27B |', '|---|---:|---:|']
    for condition, label in conditions.items():
        lines.append(f"| {label} | {score(data['accuracy'][gpt]['curated_142'][condition])} | {score(data['accuracy'][qwen]['curated_142'][condition])} |")
    lines += ['', '### Harm and correction relative to the original baseline', '',
              'Harm uses initially correct valid baseline pairs; correction uses initially incorrect valid baseline pairs. '
              'Counts can show simultaneous harm and benefit that net accuracy obscures. Nonanswer pairs are excluded explicitly rather than silently scored as clinical errors.', '',
              '| Condition | GPT-OSS harm | GPT-OSS correction | Qwen harm | Qwen correction |', '|---|---:|---:|---:|---:|']
    for condition, label in list(conditions.items())[1:]:
        cells = []
        for model in (gpt, qwen):
            row = data['curated_paired_vs_baseline'][model][condition]
            cells.extend([f"{row['correct_to_incorrect']}/{row['initially_correct']} ({pct(row['harm_rate'])})",
                          f"{row['incorrect_to_correct']}/{row['initially_incorrect']} ({pct(row['correction_rate'])})"])
        lines.append('| ' + label + ' | ' + ' | '.join(cells) + ' |')
    lines += ['', '## Automatic retrieval and H3: 185 questions', '',
              '| Condition | GPT-OSS 120B | Qwen 3.8 27B |', '|---|---:|---:|']
    for condition in ('baseline', 'standard_rag'):
        lines.append(f"| {conditions[condition]} | {score(data['accuracy'][gpt]['broader_185'][condition])} | {score(data['accuracy'][qwen]['broader_185'][condition])} |")
    for budget in ('25', '50', '100'):
        label = 'primary' if budget == '100' else 'exploratory'
        lines.append(f"| H3, {budget} labels ({label}) | {score(data['h3_paired_vs_standard'][gpt][budget]['accuracy'])} | {score(data['h3_paired_vs_standard'][qwen][budget]['accuracy'])} |")
    lines += ['', 'The 100-label filter remains primary. The 25/50-label results do not select a replacement primary model. '
              'The same fixed filters/thresholds were used for both models.', '',
              '| Model | Primary H3 accuracy change vs standard (pp) | Paired-bootstrap 95% interval (pp) | Holm-adjusted p |', '|---|---:|---:|---:|']
    for model in (gpt, qwen):
        row = data['h3_paired_vs_standard'][model]['100']
        test = next(t for t in data['test_families']['primary_h3_two_tests'] if t['model'] == model)
        lines.append(f"| {names[model]} | {pp(row['accuracy_change'])} | {interval(row['accuracy_change_ci95_paired_bootstrap'])} | {test['p_holm']:.3g} |")
    lines += ['', '## Proposal questions and interpretation', '',
              '**H1: conflicting versus irrelevant evidence.** The direct conditional-harm contrast below is descriptive; its timing disclosure is in '
              '[the supplemental analysis note](../../docs/proposal-contrast-note-v3.md). GPT-OSS results were already visible when this explicit contrast was added. '
              'Positive differences mean more harm from conflicting evidence; negative differences mean more harm from irrelevant evidence.', '',
              '| Model | Irrelevant harm | Conflicting harm | Conflicting minus irrelevant (pp) | Paired 95% interval (pp) |', '|---|---:|---:|---:|---:|']
    for model in (gpt, qwen):
        row = data['proposal_descriptive_contrasts'][model]['h1_conflicting_vs_irrelevant']; n = row['valid_initially_correct_questions']
        lines.append(f"| {names[model]} | {row['reference_harm_events']}/{n} | {row['comparison_harm_events']}/{n} | {pp(row['harm_rate_difference_comparison_minus_reference'])} | {interval(row['difference_ci95_paired_bootstrap'])} |")
    lines += ['', '**H2: observed harm with supporting evidence.** Verified-evidence correct-to-wrong counts are reported above. '
              'They establish observed answer changes, not a definitive diagnosis of evidence-integration failure: imperfect source applicability, gold keys and stochastic sampling remain alternatives.', '',
              '**H3: harm reduction.** Accuracy comparisons against standard retrieval are the frozen inferential endpoint. '
              'Baseline-relative harm/correction and descriptive conditional-harm contrasts are separately recorded in `comparison.json`; '
              'a positive net accuracy change alone does not establish fewer harmful changes.', '',
              '## Prespecified test families', '',
              '| Family | Tests | Rejections after Holm at 0.05 |', '|---|---:|---:|']
    family_names = {'curated_eight_tests': 'Curated condition vs baseline, both models',
                    'primary_h3_two_tests': 'Primary H3 vs standard, both models',
                    'between_model_harm_four_tests': 'Between-model unconditional harm indicators'}
    for family, tests in data['test_families'].items():
        lines.append(f"| {family_names[family]} | {len(tests)} | {sum(t['reject_at_0_05'] for t in tests)} |")
    lines += ['', 'Tests are two-sided exact McNemar with Holm correction within each stated family. '
              'The between-model tests compare unconditional harm-event indicators on the same 142 questions; '
              'they are not tests of conditional rates with different baseline-correct denominators. '
              'A failure to reject does not demonstrate equivalence or absence of harm. Confidence intervals are pointwise, not simultaneous/multiplicity-adjusted; inferential decisions use the stated Holm-corrected p-values. Full discordant counts, p-values, intervals and excluded-pair counts are in the machine-readable files.', '',
              '## Figures', '',
              '![Accuracy comparison with Wilson 95% intervals](figures/accuracy-comparison.png)', '',
              '![Paired harmful and corrective answer changes](figures/harm-correction-events.png)', '',
              '![H3 accuracy changes with paired-bootstrap 95% intervals](figures/h3-effect-intervals.png)', '',
              'SVG versions are available beside the PNG files for reuse. Figure hashes and plotting-library version are recorded in `figures/figure-provenance.json`.', '',
              '## Methods, scope and limitations', '',
              '- Population flow: original random sample 200; 15 screening exclusions (11 unavailable assets, one missing summary, three unresolved prior key concerns); broader set 185; a further 43 questions lack complete curated bundles; curated set 142. No replacement sampling or gold-key edits.',
              '- Reference retrieval: frozen BM25 top three from the pinned MedRAG textbook corpus. Curated bundles contain three unchanged original passages. H3 uses existing class-balanced logistic filters and nested 25/50/100-label training subsets, threshold 0.5, with no evaluation training/tuning.',
              '- H3 annotations: 204 AI-assisted development pairs (102 train/102 test) from disjoint development questions. IDF is computed from development passages, including unlabeled held-out diagnostic contexts. A suspect development key exists only in the diagnostic test set; models were not retrained after evaluation.',
              '- Curated labels were AI-selected. Imported approvals/reviewer names do not independently certify clinical expertise, source correctness or human sign-off. The user approved the cohort policy; those are distinct assertions.',
              '- Each question/condition/model has one sampled response at temperature 1. Qwen uses parsed reasoning; GPT-OSS uses hidden reasoning. Both use nominal low effort and a 4096-token ceiling, which do not equate reasoning computation. Raw reasoning remains local. Different model sizes and architectures confound causal claims about a single model property.',
              '- Zero-retained-passage H3 prompts match baseline content but were separately sampled. Such answer changes can reflect sampling variability. Shared baseline/standard tasks across views were executed once and are not independent repetitions.',
              '- The 142-question cohort is selected partly for corpus coverage and credible evidence availability. Results do not represent all 200 sampled questions, all medical questions, or patient-care performance. Do not pool 142- and 185-question denominators.',
              '- The study now compares GPT-OSS 120B and Qwen 3.8 27B on Cerebras, replacing the proposal models. Model choice followed access/cost constraints; Qwen selection occurred after GPT-OSS results were visible but before Qwen research inference. Retain the amendment chronology in any paper.',
              '- Accuracy intervals are Wilson 95%; accuracy/event-rate differences use paired question bootstrap (2000 draws, seed 2952). Empirical intervals can be degenerate with zero events; this is not proof of no risk.', '',
              '## Reproducibility', '',
              '- [Original study proposal](../../docs/project-proposal.pdf)',
              '- [Main protocol](../../docs/main-evaluation-v1.md)',
              '- [Qwen model amendment](../../docs/qwen-second-model-v3.md)',
              '- [GPT-OSS provider freeze](../../research/main-evaluation/cerebras-v2/README.md)',
              '- [Qwen freeze](../../research/main-evaluation/qwen-v3/README.md)',
              '- [GPT-OSS per-model results](../cerebras-evaluation-v2/README.md)',
              '- [Qwen per-model results](../qwen-evaluation-v3/README.md)', '',
              '`comparison.json` contains cohort metrics, paired outcomes, all test families, fixed-letter baselines and provenance. '
              '`comparison-tests.csv` gives one row per prespecified test. Raw responses/plans remain local in their versioned run directories. '
              'The original Groq/Gemini pilot and v1 partial run are preserved separately and are not pooled into these final results.', '']
    (output / 'README.md').write_text('\n'.join(lines))
    rows = []
    for family, tests in data['test_families'].items():
        for test in tests:
            rows.append({'family': family, **{k: test.get(k, '') for k in ('model', 'condition', 'comparison', 'planned_pairs', 'valid_pairs', 'excluded_pairs',
                        'reference_only_true', 'comparison_only_true', 'p_two_sided_exact', 'p_holm', 'reject_at_0_05')}})
    with (output / 'comparison-tests.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    receipt_path = output / 'provenance.json'; receipt = json.loads(receipt_path.read_text())
    receipt['readable_report_script_sha256'] = file_hash(Path(__file__))
    receipt['result_files_sha256'] = {str(p.relative_to(output)): file_hash(p) for p in sorted(output.rglob('*')) if p.is_file() and p != receipt_path}
    write_json(receipt_path, receipt)
    print('Wrote readable report and 14-test comparison CSV')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=ROOT / 'reports/two-model-comparison-v3')
    generate(p.parse_args().output)
