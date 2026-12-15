import datetime
import json
import os
import time
from pathlib import Path

from . import filter as evidence_filter
from . import providers
from .common import digest, file_hash, read_jsonl, write_json

MODELS = {'gemini': 'gemini-3.5-flash-lite', 'groq': 'openai/gpt-oss-120b',
          'openai': 'gpt-5.2-2025-12-11'}
DEFAULT_PROVIDERS = ('gemini', 'groq')
DEFAULTS = {'openai_reasoning': 'high', 'gemini_thinking': 'low',
            'groq_reasoning': 'low', 'max_output_tokens': 4096}
CONDITIONS = ('baseline', 'standard_rag', 'verified', 'irrelevant', 'conflicting', 'filtered_rag')


def load_env(path='.env'):
    """Small literal KEY=VALUE reader, never executes shell syntax or overrides existing values."""
    path = Path(path)
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        key, sep, value = line.partition('=')
        if sep and key.strip() in ('OPENAI_API_KEY', 'GEMINI_API_KEY', 'GOOGLE_API_KEY', 'GROQ_API_KEY'):
            value = value.strip().strip('\"\'')
            if value:
                os.environ.setdefault(key.strip(), value)


def make_plan(root, split, conditions, providers_selected, limit=None, settings=None, models=None,
              filter_model=None):
    root = Path(root)
    settings = {**DEFAULTS, **(settings or {})}
    models = {**MODELS, **(models or {})}
    if not conditions or len(set(conditions)) != len(conditions) or set(conditions) - set(CONDITIONS):
        raise ValueError('Conditions must be distinct supported names')
    if not providers_selected or len(set(providers_selected)) != len(providers_selected) or set(providers_selected) - set(MODELS):
        raise ValueError('Providers must be gemini, groq and/or openai')
    questions = read_jsonl(root / 'splits' / f'{split}.jsonl')
    if limit is not None:
        if limit <= 0:
            raise ValueError('Limit must be positive')
        questions = questions[:limit]
    model = None
    if 'filtered_rag' in conditions:
        if not filter_model:
            raise ValueError('filtered_rag requires --filter-model (train one with train-filter)')
        model = json.loads(Path(filter_model).read_text())
        if split in ('development',) and model.get('training_pairs'):
            trained = {qid for qid, _ in model['training_pairs']}
            if trained & {q['id'] for q in questions}:
                raise ValueError('filtered_rag would run on questions the filter was trained on')
    retrieval = {}
    if {'standard_rag', 'filtered_rag'} & set(conditions):
        retrieval = {r['question_id']: r['passages'] for r in read_jsonl(root / 'retrieval' / f'{split}.jsonl')}
    evidence = {}
    if set(conditions) & {'verified', 'irrelevant', 'conflicting'}:
        evidence = {(r['question_id'], r['condition']): r['passages']
                    for r in read_jsonl(root / 'evidence' / f'{split}.jsonl')}
    tasks = []
    # Order question -> condition -> provider, reducing provider/time confounding.
    for q in questions:
        for condition in conditions:
            if condition == 'baseline':
                passages = []
            elif condition in ('standard_rag', 'filtered_rag'):
                passages = retrieval.get(q['id'], [])
            else:
                passages = evidence.get((q['id'], condition), [])
            if condition != 'baseline' and len(passages) != 3:
                raise ValueError(f'Missing three approved/retrieved passages for {q["id"]}/{condition}')
            probs = None
            if condition == 'filtered_rag':
                # Keeps 0-3 of the same frozen top-3 passages; zero kept means a baseline-style prompt.
                passages, probs = evidence_filter.filter_passages(model, q, passages)
            for provider in providers_selected:
                payload = providers.request_payload(provider, models[provider], q, passages, settings)
                task = {'question_id': q['id'], 'condition': condition, 'provider': provider,
                        'model': models[provider], 'gold_answer': q['answer'],
                        'options': sorted(q['options']), 'passage_ids': [p['id'] for p in passages],
                        'evidence_hash': digest(passages), 'payload': payload}
                if probs is not None:
                    task['filter_probabilities'] = [round(v, 4) for v in probs]
                task['task_id'] = digest(task)
                tasks.append(task)
    # Include source code so a resumed run never silently mixes changed implementations.
    source_hash = digest({p.name: file_hash(p) for p in sorted(Path(__file__).parent.glob('*.py'))})
    plan = {'split': split, 'conditions': conditions, 'providers': providers_selected,
            'questions': len(questions), 'settings': settings,
            'models': {p: models[p] for p in providers_selected},
            'source_hash': source_hash, 'tasks': tasks}
    if model:
        plan['filter_model_id'] = model['model_id']
    plan['plan_id'] = digest(plan)
    return plan


def run(plan, out, live=False, max_calls=None, retry_errors=False, transport=None, pause=30):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if max_calls is not None and max_calls <= 0:
        raise ValueError('max-calls must be positive')
    if not isinstance(pause, (int, float)) or not 0 <= pause <= 60:
        raise ValueError('pause must be between 0 and 60 seconds')
    plan_path = out / 'plan.json'
    if plan_path.exists() and json.loads(plan_path.read_text())['plan_id'] != plan['plan_id']:
        raise ValueError('Run plan changed; choose a new output directory')
    if not live:
        write_json(plan_path, plan)
        return {'mode': 'dry_run', 'planned_calls': len(plan['tasks']), 'output': str(out),
                'note': 'Request payloads generated; no API calls or fabricated predictions.'}
    load_env()
    for provider in plan['providers']:
        providers.credential(provider)
    write_json(plan_path, plan)
    results_path = out / 'responses.jsonl'
    prior = read_jsonl(results_path) if results_path.exists() else []
    latest = {r['task_id']: r for r in prior}
    calls = 0
    transport = transport or providers.post
    # One writer per run directory. Exclusive lock prevents overlapping paid runs.
    lock = out / '.run.lock'
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError('Run directory is locked; check for an active process before removing .run.lock') from None
    try:
        os.close(fd)
        with results_path.open('a') as f:
            for task in plan['tasks']:
                previous = latest.get(task['task_id'])
                if previous and not (retry_errors and previous['status'] == 'api_error'):
                    continue
                if max_calls is not None and calls >= max_calls:
                    break
                started = time.monotonic()
                row = {k: v for k, v in task.items() if k not in ('payload', 'options')}
                row['started_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                raw = None
                try:
                    raw = transport(task['provider'], task['model'], task['payload'])
                    row.update(providers.extract(task['provider'], raw, task['options']))
                except (RuntimeError, ValueError, TypeError) as exc:
                    row.update(status='api_error', answer=None, error=str(exc))
                row['elapsed_seconds'] = round(time.monotonic() - started, 3)
                row['correct'] = row.get('answer') == task['gold_answer'] if row['status'] == 'ok' else None
                row['raw_response'] = raw
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
                f.flush()
                os.fsync(f.fileno())
                calls += 1
                print(f'{calls}: {task["question_id"]} {task["provider"]} {task["condition"]}: {row["status"]}', flush=True)
                # Fail fast on auth, unavailable model, or hard request schema errors.
                if row['status'] == 'api_error':
                    raise RuntimeError(f'API call failed; preserved prior responses. {row["error"]}')
                if pause:
                    time.sleep(pause)
    finally:
        lock.unlink(missing_ok=True)
    return {'mode': 'live', 'new_calls': calls, 'planned_calls': len(plan['tasks']), 'output': str(out)}
