import collections
import json
import math
import random
from pathlib import Path

from .common import read_jsonl, write_json


def ratio(n, d):
    return n / d if d else None


def wilson(n, d):
    if not d:
        return None
    z = 1.95996398454
    p = n / d
    center = (p + z*z/(2*d)) / (1 + z*z/d)
    half = z * math.sqrt(p*(1-p)/d + z*z/(4*d*d)) / (1 + z*z/d)
    return [max(0, center-half), min(1, center+half)]


def paired_metrics(pairs):
    n = len(pairs)
    initially_correct = sum(a for a, b in pairs)
    harmed = sum(a and not b for a, b in pairs)
    corrected = sum(not a and b for a, b in pairs)
    delta = ratio(corrected - harmed, n)
    interval = None
    if pairs:
        rng = random.Random(2952)
        changes = [int(b) - int(a) for a, b in pairs]
        means = sorted(sum(rng.choices(changes, k=n))/n for _ in range(2000))
        interval = [means[49], means[1949]]
    return {'valid_pairs': n, 'initially_correct': initially_correct,
            'initially_incorrect': n-initially_correct, 'correct_to_incorrect': harmed,
            'incorrect_to_correct': corrected,
            'harm_rate': ratio(harmed, initially_correct), 'harm_rate_ci95': wilson(harmed, initially_correct),
            'correction_rate': ratio(corrected, n-initially_correct),
            'correction_rate_ci95': wilson(corrected, n-initially_correct),
            'accuracy_change': delta, 'accuracy_change_ci95_paired_bootstrap': interval}


def report(run_dir):
    run_dir = Path(run_dir)
    plan = json.loads((run_dir / 'plan.json').read_text())
    path = run_dir / 'responses.jsonl'
    responses = read_jsonl(path) if path.exists() else []
    allowed = {t['task_id'] for t in plan['tasks']}
    if any(r['task_id'] not in allowed for r in responses):
        raise ValueError('Responses contain tasks outside the saved plan')
    latest = {r['task_id']: r for r in responses}
    lookup = {(r['question_id'], r['provider'], r['condition']): r for r in latest.values()}
    groups, comparisons = [], []
    for provider in plan['providers']:
        for condition in plan['conditions']:
            tasks = [t for t in plan['tasks'] if t['provider'] == provider and t['condition'] == condition]
            rows = [latest[t['task_id']] for t in tasks if t['task_id'] in latest]
            valid = [r for r in rows if r['status'] == 'ok']
            correct = sum(r['correct'] for r in valid)
            groups.append({'provider': provider, 'model': plan.get('models', {}).get(provider),
                           'condition': condition, 'planned': len(tasks),
                           'attempted': len(rows), 'valid': len(valid), 'missing': len(tasks)-len(rows),
                           'statuses': dict(collections.Counter(r['status'] for r in rows)),
                           'correct': correct, 'valid_accuracy': ratio(correct, len(valid)),
                           'valid_accuracy_ci95': wilson(correct, len(valid)),
                           'attempted_accuracy_nonanswers_incorrect': ratio(correct, len(rows))})
            if condition == 'baseline':
                continue
            pairs = []
            for t in tasks:
                a = lookup.get((t['question_id'], provider, 'baseline'))
                b = lookup.get((t['question_id'], provider, condition))
                if a and b and a['status'] == b['status'] == 'ok':
                    pairs.append((a['correct'], b['correct']))
            comparisons.append({'provider': provider, 'condition': condition,
                                'planned_pairs': len(tasks), 'excluded_pairs': len(tasks)-len(pairs),
                                **paired_metrics(pairs)})
    result = {'plan_id': plan['plan_id'], 'split': plan['split'], 'models': plan.get('models', {}),
              'settings': plan.get('settings', {}), 'accuracy': groups,
              'paired_comparisons': comparisons,
              'policy': 'Harm/correction use valid matched pairs only; inspect excluded_pairs and status counts. '
                        'API errors, refusals, blocks and malformed/truncated answers are never silently scored as clinical errors. '
                        'Attempted accuracy with nonanswers counted incorrect is also provided. '
                        'Wilson intervals for proportions; paired question bootstrap (2000 draws, seed 2952) for accuracy change.'}
    write_json(run_dir / 'summary.json', result)
    lines = ['# Evaluation report', '', f"Split: {plan['split']}. Planned calls: {len(plan['tasks'])}.", '',
             '| Provider | Model | Condition | Valid / planned | Correct | Valid accuracy |',
             '|---|---|---|---:|---:|---:|']
    for g in groups:
        acc = '-' if g['valid_accuracy'] is None else f"{g['valid_accuracy']:.1%}"
        lines.append(f"| {g['provider']} | {g['model'] or '-'} | {g['condition']} | {g['valid']} / {g['planned']} | {g['correct']} | {acc} |")
    lines += ['', 'No live predictions are available.' if not latest else 'See summary.json for statuses, paired harm/correction rates and confidence intervals.', '', result['policy'], '']
    (run_dir / 'report.md').write_text('\n'.join(lines))
    return result
