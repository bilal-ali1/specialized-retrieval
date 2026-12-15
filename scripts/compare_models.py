"""Prespecified paired analyses for the completed GPT-OSS and Qwen model evaluations."""
import argparse
import collections
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
from medqa_eval.common import file_hash, read_jsonl, write_json
from medqa_eval.report import paired_metrics, wilson
from cerebras_evaluation import verify as verify_gpt
from qwen_evaluation import verify as verify_qwen
from report_cerebras_evaluation import validate_complete

MODELS = ('gpt-oss-120b', 'qwen-3.8-27b')
CONDITIONS = ('baseline', 'standard_rag', 'verified', 'irrelevant', 'conflicting')


def exact_mcnemar(pairs):
    b = sum(bool(a) and not bool(z) for a, z in pairs)
    c = sum(not bool(a) and bool(z) for a, z in pairs)
    n = b + c
    p = min(1.0, 2 * sum(math.comb(n, k) for k in range(min(b, c) + 1)) / (2 ** n)) if n else 1.0
    return {'valid_pairs': len(pairs), 'reference_only_true': b, 'comparison_only_true': c,
            'discordant_pairs': n, 'p_two_sided_exact': p}


def holm(tests):
    output = [dict(t) for t in tests]
    order = sorted(range(len(output)), key=lambda i: output[i]['p_two_sided_exact'])
    previous = 0.0
    for rank, i in enumerate(order):
        previous = max(previous, min(1.0, (len(order) - rank) * output[i]['p_two_sided_exact']))
        output[i].update(p_holm=previous, reject_at_0_05=previous <= .05)
    return output


def view_index(plan, latest, view):
    tasks = {t['task_id']: t for t in plan['tasks']}
    output = {}
    for tid in plan['views'][view]['task_ids']:
        task = tasks[tid]; key = (task['question_id'], task['condition'])
        if key in output:
            raise ValueError('Duplicate question/condition in a view')
        output[key] = (task, latest[tid])
    return output


def matched_pairs(reference, comparison, reference_condition, comparison_condition):
    left = {qid: row for (qid, condition), (task, row) in reference.items() if condition == reference_condition}
    right = {qid: row for (qid, condition), (task, row) in comparison.items() if condition == comparison_condition}
    if set(left) != set(right):
        raise ValueError('Compared question sets differ')
    return [(left[q]['correct'], right[q]['correct']) for q in sorted(left)
            if left[q]['status'] == right[q]['status'] == 'ok'], len(left)


def accuracy(index):
    output = {}
    for condition in dict.fromkeys(condition for qid, condition in index):
        rows = [row for (qid, cond), (task, row) in index.items() if cond == condition]
        valid = [r for r in rows if r['status'] == 'ok']; correct = sum(r['correct'] for r in valid)
        output[condition] = {'planned': len(rows), 'valid': len(valid), 'correct': correct,
                             'accuracy': correct / len(valid) if valid else None,
                             'wilson_ci95': wilson(correct, len(valid)),
                             'statuses': dict(collections.Counter(r['status'] for r in rows))}
    return output


def event_contrast(pairs):
    """Descriptive paired event-rate contrast; no extra confirmatory test family."""
    n = len(pairs); left = sum(a for a, b in pairs); right = sum(b for a, b in pairs)
    paired = paired_metrics(pairs)
    return {'valid_initially_correct_questions': n, 'reference_harm_events': left, 'comparison_harm_events': right,
            'reference_harm_rate': left / n if n else None, 'comparison_harm_rate': right / n if n else None,
            'harm_rate_difference_comparison_minus_reference': paired['accuracy_change'],
            'difference_ci95_paired_bootstrap': paired['accuracy_change_ci95_paired_bootstrap'],
            'scope': 'Descriptive proposal-motivated contrast, not a new confirmatory p-value'}


def harm_contrast(index, reference, comparison):
    """index must include matched baseline plus the two evidence conditions."""
    qids = sorted({qid for qid, condition in index if condition == 'baseline'})
    pairs = []
    for qid in qids:
        rows = [index[qid, c][1] for c in ('baseline', reference, comparison)]
        if all(r['status'] == 'ok' for r in rows) and rows[0]['correct']:
            pairs.append((not rows[1]['correct'], not rows[2]['correct']))
    return {'reference_condition': reference, 'comparison_condition': comparison, **event_contrast(pairs)}


def compare(output):
    if output.exists():
        raise ValueError('Use a fresh comparison output path')
    roots = {MODELS[0]: ROOT / 'runs/main-evaluation-cerebras-v2', MODELS[1]: ROOT / 'runs/main-evaluation-qwen-v3'}
    freezes = {MODELS[0]: ROOT / 'research/main-evaluation/cerebras-v2', MODELS[1]: ROOT / 'research/main-evaluation/qwen-v3'}
    verified, records, indexes = {}, {}, {}
    for model, verifier in [(MODELS[0], verify_gpt), (MODELS[1], verify_qwen)]:
        freeze, plan, commit = verifier(freezes[model], roots[model])
        latest = validate_complete(plan, read_jsonl(roots[model] / 'responses.jsonl'))
        verified[model] = {'freeze_commit': commit, 'plan_id': plan['plan_id'], 'plan_sha256': file_hash(roots[model] / 'plan.json'),
                            'raw_responses_sha256': file_hash(roots[model] / 'responses.jsonl'), 'valid': sum(r['status'] == 'ok' for r in latest.values())}
        records[model] = plan
        indexes[model] = {name: view_index(plan, latest, name) for name in plan['views']}
    for view in indexes[MODELS[0]]:
        a, b = indexes[MODELS[0]][view], indexes[MODELS[1]][view]
        if set(a) != set(b): raise ValueError('Model cohorts differ')
        for key in a:
            ta, tb = a[key][0], b[key][0]
            if any(ta[k] != tb[k] for k in ('question_id', 'condition', 'passage_ids', 'evidence_hash', 'gold_answer', 'options')) or ta['payload']['messages'] != tb['payload']['messages']:
                raise ValueError('Models received different substantive inputs: ' + str(key))
    curated_tests, h3_tests, between_tests, paired, h3, all_accuracy = [], [], [], {}, {}, {}
    proposal_contrasts = {}
    for model in MODELS:
        views = indexes[model]; cur, auto = views['curated'], views['automatic']
        all_accuracy[model] = {'curated_142': accuracy(cur), 'broader_185': accuracy(auto)}
        paired[model] = {}
        proposal_contrasts[model] = {'h1_conflicting_vs_irrelevant': harm_contrast(cur, 'irrelevant', 'conflicting'),
                                      'h3_baseline_relative_harm': {}}
        for condition in CONDITIONS[1:]:
            pairs, planned = matched_pairs(cur, cur, 'baseline', condition)
            paired[model][condition] = {'planned_pairs': planned, 'excluded_pairs': planned - len(pairs), **paired_metrics(pairs)}
            curated_tests.append({'model': model, 'comparison': condition + '_vs_baseline', 'planned_pairs': planned,
                                  'excluded_pairs': planned - len(pairs), **exact_mcnemar(pairs)})
        h3[model] = {}
        for budget in (25, 50, 100):
            view = views[f'filter-{budget}']
            pairs, planned = matched_pairs(auto, view, 'standard_rag', 'filtered_rag')
            h3[model][str(budget)] = {'reference': 'standard_rag', 'primary': budget == 100,
                                    'planned_pairs': planned, 'excluded_pairs': planned - len(pairs),
                                    **paired_metrics(pairs), 'accuracy': accuracy(view)['filtered_rag']}
            base_pairs, base_planned = matched_pairs(auto, view, 'baseline', 'filtered_rag')
            h3[model][str(budget)]['paired_against_original_baseline'] = {'planned_pairs': base_planned,
                                'excluded_pairs': base_planned - len(base_pairs), **paired_metrics(base_pairs)}
            proposal_contrasts[model]['h3_baseline_relative_harm'][str(budget)] = harm_contrast({**auto, **view}, 'standard_rag', 'filtered_rag')
            if budget == 100:
                h3_tests.append({'model': model, 'comparison': 'filter_100_vs_standard', 'planned_pairs': planned,
                                 'excluded_pairs': planned - len(pairs), **exact_mcnemar(pairs)})
    a, b = indexes[MODELS[0]]['curated'], indexes[MODELS[1]]['curated']
    qids = sorted({qid for qid, condition in a})
    for condition in CONDITIONS[1:]:
        pairs = []
        for qid in qids:
            rows = [a[qid, 'baseline'][1], a[qid, condition][1], b[qid, 'baseline'][1], b[qid, condition][1]]
            if all(row['status'] == 'ok' for row in rows):
                pairs.append((rows[0]['correct'] and not rows[1]['correct'], rows[2]['correct'] and not rows[3]['correct']))
        between_tests.append({'condition': condition, 'reference_model': MODELS[0], 'comparison_model': MODELS[1],
                              'outcome': 'unconditional harm event indicator on matched questions',
                              'planned_pairs': len(qids), 'excluded_pairs': len(qids) - len(pairs), **exact_mcnemar(pairs)})
    fixed_letters = {}
    for view in ('curated', 'automatic'):
        qkeys = {qid: task['gold_answer'] for (qid, cond), (task, row) in indexes[MODELS[0]][view].items()}
        fixed_letters[view] = {letter: {'correct': sum(key == letter for key in qkeys.values()), 'questions': len(qkeys),
                                      'accuracy': sum(key == letter for key in qkeys.values()) / len(qkeys)} for letter in 'ABCD'}
    result = {'models': list(MODELS), 'provider': 'cerebras', 'curated_questions': len(qids), 'broader_questions': 185,
              'all_substantive_inputs_matched': True, 'provenance': verified, 'accuracy': all_accuracy,
              'curated_paired_vs_baseline': paired, 'h3_paired_vs_standard': h3,
              'test_families': {'curated_eight_tests': holm(curated_tests), 'primary_h3_two_tests': holm(h3_tests),
                                'between_model_harm_four_tests': holm(between_tests)},
              'fixed_letter_baselines': fixed_letters,
              'proposal_descriptive_contrasts': proposal_contrasts,
              'supplement_timing': 'Direct proposal harm contrasts added after GPT-OSS results were visible and before Qwen completion/reporting; no new confirmatory p-values or changes to original test families',
              'policy': 'Prespecified families and exact paired tests; Holm within each family; no exploratory-budget promotion. Different model sizes/native reasoning are not controlled causal factors.'}
    output.mkdir(parents=True); write_json(output / 'comparison.json', result)
    write_json(output / 'provenance.json', {'inputs': verified, 'comparison_sha256': file_hash(output / 'comparison.json'),
                'analysis_script_sha256': file_hash(Path(__file__)), 'substantive_input_matching_verified': True})
    print(json.dumps({'report': str(output), 'model_valid_counts': {m: verified[m]['valid'] for m in MODELS},
                      'family_sizes': {k: len(v) for k, v in result['test_families'].items()}}, indent=2))
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=ROOT / 'reports/two-model-comparison-v3')
    compare(p.parse_args().output)
