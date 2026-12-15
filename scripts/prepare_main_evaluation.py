"""Freeze approved cohort policy and prepare deduplicated main request plans, without inference."""
import argparse
import csv
import datetime
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from medqa_eval.common import digest, file_hash, read_jsonl, write_json, write_jsonl
from medqa_eval.evidence import CURATED, validate_review
from medqa_eval.filter import load_labels, metrics, matrix, predict
from medqa_eval.retrieval import Retriever
from medqa_eval.runner import make_plan, run
from audit_evaluation_cohort import audit


def union_plan(views, question_order):
    tasks, membership = {}, {}
    for name, plan in views.items():
        for task in plan['tasks']:
            tid = task['task_id']
            if tid in tasks and tasks[tid] != task:
                raise ValueError('Task ID collision')
            tasks[tid] = task
            membership.setdefault(tid, []).append(name)
    first = next(iter(views.values()))
    if any(p['settings'] != first['settings'] or p['models'] != first['models'] or p['source_hash'] != first['source_hash'] for p in views.values()):
        raise ValueError('Views have inconsistent models/settings/code')
    conditions = ['baseline', 'standard_rag', *CURATED, 'filtered_rag']
    order = {qid: i for i, qid in enumerate(question_order)}
    def sort_key(task):
        budgets = [int(n.split('-')[1]) for n in membership[task['task_id']] if n.startswith('filter-')]
        return (order[task['question_id']], conditions.index(task['condition']), min(budgets, default=0), first['providers'].index(task['provider']))
    result = {'split': 'evaluation-union', 'conditions': conditions, 'providers': first['providers'],
              'questions': len(question_order), 'settings': first['settings'], 'models': first['models'],
              'source_hash': first['source_hash'], 'tasks': sorted(tasks.values(), key=sort_key),
              'views': {name: {'plan_id': p['plan_id'], 'task_ids': [t['task_id'] for t in p['tasks']]} for name, p in views.items()}}
    result['plan_id'] = digest(result)
    return result


def prepare(data, freeze_dir, output):
    data, freeze_dir, output = Path(data), Path(freeze_dir), Path(output)
    if freeze_dir.exists() or output.exists():
        raise ValueError('Choose fresh freeze and run directories; never overwrite')
    questions, decisions, audit_summary = audit(data)
    draft = json.loads((ROOT / 'research/evaluation-screening/draft-v1/summary.json').read_text())
    if audit_summary['source_sha256'] != draft['source_sha256']:
        raise ValueError('Reviewed source data changed since the approved draft')
    primary = [r['question_id'] for r in decisions if r['proposed_primary_include'] == 'yes']
    broader = [r['question_id'] for r in decisions if r['proposed_broader_include'] == 'yes']
    if len(primary) != 142 or len(broader) != 185 or not set(primary) < set(broader):
        raise ValueError('Cohorts differ from the approved proposal')
    labels = load_labels(data / 'reviews/h3_pairs.csv')
    train_ids = {r['question_id'] for r in labels if r['set'] == 'train'}
    test_ids = {r['question_id'] for r in labels if r['set'] == 'test'}
    dev_ids = {q['id'] for q in read_jsonl(data / 'splits/development.jsonl')}
    if train_ids & test_ids or not (train_ids | test_ids) <= dev_ids:
        raise ValueError('H3 train/test membership is invalid')
    with (data / 'reviews/evaluation.csv').open(newline='') as f:
        source_rows = list(csv.DictReader(f))
    selected = [r for r in source_rows if r['question_id'] in set(primary)]
    evidence, compact = [], []
    retriever = Retriever(data / 'bm25.sqlite')
    try:
        for row in selected:
            passages = validate_review(row, retriever)
            evidence.append({'question_id': row['question_id'], 'condition': row['condition'], 'passages': passages,
                             'annotation_metadata': row})
            compact.append({'question_id': row['question_id'], 'condition': row['condition'],
                            'passage_ids': row['passage_ids'], 'passages_sha256': digest(passages),
                            'annotation_sha256': digest(row), 'source_status': row['status'],
                            'source_reviewer': row['reviewer'], 'source_checked': row['source_checked']})
    finally:
        retriever.close()
    if len(evidence) != 426:
        raise ValueError('Expected 426 complete curated bundles')
    models = {}
    for budget in (25, 50, 100):
        path = data / f'filter/model-{budget}.json'
        model = json.loads(path.read_text())
        if model['threshold'] != 0.5 or not {qid for qid, _ in model['training_pairs']} <= train_ids:
            raise ValueError('Filter training membership/threshold mismatch')
        models[budget] = model
    summary = json.loads((data / 'filter/summary.json').read_text())
    if summary['labels_sha256'] != digest(labels):
        raise ValueError('H3 label snapshot mismatch')
    for budget, model in models.items():
        x, y = matrix(data, [r for r in labels if r['set'] == 'test'], model['idf'])
        if metrics(y, predict(model, x)) != summary['budgets'][str(budget)]['test']:
            raise ValueError('Saved H3 diagnostics do not reproduce')
    freeze_dir.mkdir(parents=True)
    output.mkdir(parents=True)
    for name, items in [('cohort-decisions.csv', decisions), ('curated-evidence-manifest.csv', compact)]:
        if name == 'cohort-decisions.csv':
            items = [{**r, 'review_status': 'adopted_cohort_policy', 'reviewer': 'User approval in chat, 2026-12-15',
                      'adjudication': 'Adopted as proposed; no new clinical bundle certification'} for r in items]
        with (freeze_dir / name).open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(items[0])); w.writeheader(); w.writerows(items)
    for name, ids in [('primary-ids.json', primary), ('broader-ids.json', broader)]:
        write_json(freeze_dir / name, {'status': 'adopted', 'question_ids': ids})
    retrieval = read_jsonl(data / 'retrieval/evaluation.jsonl')
    for cohort, ids in [('curated', primary), ('broader', broader)]:
        root = output / 'inputs' / cohort
        write_jsonl(root / 'splits/evaluation.jsonl', [q for q in questions if q['id'] in set(ids)])
        write_jsonl(root / 'retrieval/evaluation.jsonl', [r for r in retrieval if r['question_id'] in set(ids)])
        if cohort == 'curated':
            write_jsonl(root / 'evidence/evaluation.jsonl', evidence)
    snapshots = output / 'snapshots'
    snapshots.mkdir()
    for name in ['reviews/evaluation.csv', 'reviews/h3_pairs.csv', 'filter/summary.json', *[f'filter/model-{b}.json' for b in models]]:
        target = snapshots / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(data / name, target)
    views = {
        'curated': make_plan(output / 'inputs/curated', 'evaluation', ['baseline', 'standard_rag', *CURATED], ['gemini', 'groq']),
        'automatic': make_plan(output / 'inputs/broader', 'evaluation', ['baseline', 'standard_rag'], ['gemini', 'groq']),
    }
    for budget in models:
        views[f'filter-{budget}'] = make_plan(output / 'inputs/broader', 'evaluation', ['filtered_rag'], ['gemini', 'groq'],
                                             filter_model=snapshots / f'filter/model-{budget}.json')
    for name, plan in views.items():
        run(plan, output / 'views' / name, live=False)
    master = union_plan(views, broader)
    run(master, output / 'experiment', live=False)
    files = {str(p.relative_to(output)): file_hash(p) for p in sorted(output.rglob('*')) if p.is_file()}
    record = {'version': 'main-evaluation-v1', 'created_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'approval_basis': 'User reviewed documents and approved proceeding on 2026-12-15',
              'clinical_signoff': 'Imported AI-label provenance preserved; cohort approval does not certify clinical correctness',
              'protocol_sha256': file_hash(ROOT / 'docs/main-evaluation-v1.md'),
              'preparer_sha256': file_hash(Path(__file__)),
              'source_sha256': {**audit_summary['source_sha256'], 'retrieval/evaluation.jsonl': file_hash(data / 'retrieval/evaluation.jsonl'),
                                'splits/development.jsonl': file_hash(data / 'splits/development.jsonl'),
                                'retrieval/development.jsonl': file_hash(data / 'retrieval/development.jsonl')},
              'public_files_sha256': {p.name: file_hash(p) for p in sorted(freeze_dir.iterdir())},
              'local_files_sha256': files, 'plan_id': master['plan_id'], 'source_hash': master['source_hash'],
              'models': master['models'], 'settings': master['settings'], 'primary_questions': len(primary),
              'broader_questions': len(broader), 'curated_bundles': len(evidence), 'unique_requests': len(master['tasks']),
              'view_requests': {name: len(p['tasks']) for name, p in views.items()},
              'filter_models': {str(b): {'model_id': m['model_id'], 'sha256': file_hash(snapshots / f'filter/model-{b}.json'), 'threshold': m['threshold']} for b, m in models.items()},
              'inference_performed_at_preparation': False}
    write_json(freeze_dir / 'freeze.json', record)
    print(json.dumps({k: record[k] for k in ['primary_questions', 'broader_questions', 'curated_bundles', 'unique_requests', 'view_requests', 'plan_id']}, indent=2))
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=Path('data'))
    parser.add_argument('--freeze-dir', type=Path, default=Path('research/main-evaluation/v1'))
    parser.add_argument('--output', type=Path, default=Path('runs/main-evaluation-v1'))
    args = parser.parse_args()
    prepare(args.data_dir, args.freeze_dir, args.output)
