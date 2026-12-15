"""Validate a completed Cerebras run and write cohort-aware descriptive reports."""
import argparse
import collections
import csv
import datetime
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
from extensions import cerebras
from cerebras_evaluation import verify
from medqa_eval.common import digest, file_hash, read_jsonl, write_json, write_jsonl
from medqa_eval.report import report, paired_metrics


def validate_complete(plan, rows):
    tasks = {t['task_id']: t for t in plan['tasks']}
    latest = {}
    for row in rows:
        task = tasks.get(row['task_id'])
        if task is None or any(row[k] != task[k] for k in ('question_id', 'provider', 'model', 'condition', 'passage_ids', 'evidence_hash')):
            raise ValueError('Response does not match planned inputs')
        if row['status'] != 'api_error':
            parsed = cerebras.extract(row['raw_response'], task['options'])
            if any(parsed[k] != row[k] for k in ('status', 'answer', 'returned_model')):
                raise ValueError('Raw response reparsing differs from recorded answer')
            if row['correct'] != (row['answer'] == task['gold_answer'] if row['status'] == 'ok' else None):
                raise ValueError('Correctness flag does not match gold')
        latest[row['task_id']] = row
    if set(latest) != set(tasks) or any(r['status'] == 'api_error' for r in latest.values()):
        raise ValueError('Run incomplete or contains unresolved API errors; do not publish final accuracy')
    return latest


def generate(run_dir, freeze_dir, output):
    if output.exists():
        raise ValueError('Choose a new report directory; never overwrite')
    freeze, plan, version = verify(freeze_dir, run_dir)
    rows = read_jsonl(run_dir / 'responses.jsonl')
    latest = validate_complete(plan, rows)
    output.mkdir(parents=True)
    lookup = {t['task_id']: t for t in plan['tasks']}
    stats, h3 = {}, {}
    for view, membership in plan['views'].items():
        ids = list(membership['task_ids'])
        if view.startswith('filter-'):
            ids = plan['views']['automatic']['task_ids'] + ids
        tasks = [lookup[tid] for tid in ids]
        derived = {k: plan[k] for k in ('providers', 'models', 'settings', 'source_hash')}
        derived.update(split=view, questions=len({t['question_id'] for t in tasks}), tasks=tasks,
                       conditions=list(dict.fromkeys(t['condition'] for t in tasks)), parent_plan_id=plan['plan_id'])
        derived['plan_id'] = digest(derived)
        local = run_dir / 'analysis' / view
        if local.exists():
            raise ValueError('Analysis view already exists: ' + view)
        write_json(local / 'plan.json', derived)
        write_jsonl(local / 'responses.jsonl', [latest[tid] for tid in ids])
        result = report(local)
        write_json(output / (view + '-summary.json'), result)
        stats[view] = result
        if view.startswith('filter-'):
            index = {(t['question_id'], t['condition']): latest[t['task_id']] for t in tasks}
            pairs = [(index[qid, 'standard_rag']['correct'], index[qid, 'filtered_rag']['correct'])
                     for qid in sorted({t['question_id'] for t in tasks})
                     if index[qid, 'standard_rag']['status'] == index[qid, 'filtered_rag']['status'] == 'ok']
            filter_tasks = [lookup[tid] for tid in membership['task_ids']]
            h3[view] = {'reference_condition': 'standard_rag', **paired_metrics(pairs),
                        'passages_retained': dict(sorted(collections.Counter(len(t['passage_ids']) for t in filter_tasks).items()))}
    write_json(output / 'h3-versus-standard.json', h3)
    fields = ['question_id', 'provider', 'model', 'condition', 'answer', 'gold_answer', 'correct', 'elapsed_seconds', 'task_id']
    with (output / 'predictions.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader()
        w.writerows(latest[t['task_id']] for t in plan['tasks'])
    usage = collections.Counter()
    for row in rows:
        u = row.get('usage') or {}
        usage.update(prompt_tokens=u.get('prompt_tokens', 0), completion_tokens=u.get('completion_tokens', 0),
                     total_tokens=u.get('total_tokens', 0), reasoning_tokens=u.get('completion_tokens_details', {}).get('reasoning_tokens', 0),
                     cached_input_tokens=u.get('prompt_tokens_details', {}).get('cached_tokens', 0))
    write_json(output / 'usage.json', {**dict(usage), 'responses': len(rows),
               'median_latency_seconds': statistics.median(r['elapsed_seconds'] for r in latest.values()),
               'returned_models': sorted({r['returned_model'] for r in latest.values()}),
               'undiscounted_list_price_estimate_usd': (usage['prompt_tokens'] * .35 + usage['completion_tokens'] * .75) / 1e6,
               'price_basis': 'Cerebras public standard list prices checked 2026-12-15; not an audit of charges/credits; no cache discount assumed'})
    write_json(output / 'provenance.json', {'freeze_git_commit': version, 'freeze_sha256': file_hash(freeze_dir / 'freeze.json'),
               'plan_id': plan['plan_id'], 'plan_sha256': file_hash(run_dir / 'plan.json'),
               'responses_sha256': file_hash(run_dir / 'responses.jsonl'), 'saved_attempts': len(rows),
               'unique_tasks': len(latest), 'valid_tasks': sum(r['status'] == 'ok' for r in latest.values()),
               'completed_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
               'all_responses_reparsed_and_matched_to_plan': True, 'parent_inputs_and_freeze_verified': True,
               'analysis_scope': 'Descriptive single-provider results; full two-model test families await the second model',
               'result_files_sha256': {p.name: file_hash(p) for p in sorted(output.iterdir()) if p.is_file()}})
    print(json.dumps({'results': str(output), 'unique_tasks': len(latest), 'valid': sum(r['status'] == 'ok' for r in latest.values())}, indent=2))
    return stats, h3


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run-dir', type=Path, default=ROOT / 'runs/main-evaluation-cerebras-v2')
    p.add_argument('--freeze-dir', type=Path, default=ROOT / 'research/main-evaluation/cerebras-v2')
    p.add_argument('--output', type=Path, default=ROOT / 'reports/cerebras-evaluation-v2')
    a = p.parse_args(); generate(a.run_dir, a.freeze_dir, a.output)
