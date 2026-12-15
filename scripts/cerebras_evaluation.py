"""Prepare and run a separately frozen Cerebras GPT-OSS evaluation using the v1 evidence."""
import argparse
import copy
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
from extensions import cerebras
from medqa_eval.common import digest, file_hash, read_jsonl, write_json
from run_frozen_main import verify as verify_parent

DEFAULT_FREEZE = ROOT / 'research/main-evaluation/cerebras-v2'
DEFAULT_RUN = ROOT / 'runs/main-evaluation-cerebras-v2'


def convert_task(original):
    task = copy.deepcopy(original)
    task.pop('task_id')
    task.update(provider='cerebras', model=cerebras.MODEL)
    payload = task['payload']
    payload['model'] = cerebras.MODEL
    payload.pop('include_reasoning', None)
    payload['reasoning_format'] = 'hidden'
    task['task_id'] = digest(task)
    return task


def prepare(freeze_dir, output):
    if freeze_dir.exists() or output.exists():
        raise ValueError('Choose fresh paths; existing freezes/runs are never overwritten')
    parent_freeze, parent, parent_commit = verify_parent(ROOT / 'research/main-evaluation/v1', ROOT / 'runs/main-evaluation-v1')
    originals = [t for t in parent['tasks'] if t['provider'] == 'groq']
    tasks = [convert_task(t) for t in originals]
    mapping = {old['task_id']: new['task_id'] for old, new in zip(originals, tasks)}
    plan = {'split': 'evaluation-cerebras-v2', 'providers': ['cerebras'], 'models': {'cerebras': cerebras.MODEL},
            'conditions': parent['conditions'], 'questions': parent['questions'], 'settings': parent['settings'],
            'source_hash': parent['source_hash'], 'tasks': tasks,
            'views': {name: {'task_ids': [mapping[tid] for tid in view['task_ids'] if tid in mapping]}
                      for name, view in parent['views'].items()},
            'parent_plan_id': parent['plan_id'], 'parent_freeze_git_commit': parent_commit}
    plan['plan_id'] = digest(plan)
    if len(tasks) != 1351 or len({t['task_id'] for t in tasks}) != 1351:
        raise ValueError('Unexpected task count or duplicate tasks')
    freeze_dir.mkdir(parents=True)
    output.mkdir(parents=True)
    write_json(output / 'plan.json', plan)
    write_json(output / 'parent-task-map.json', mapping)
    code = [Path(__file__).resolve(), ROOT / 'extensions/cerebras.py', *sorted((ROOT / 'medqa_eval').glob('*.py'))]
    record = {'version': 'cerebras-v2', 'created_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'parent_freeze_git_commit': parent_commit, 'parent_freeze_sha256': file_hash(ROOT / 'research/main-evaluation/v1/freeze.json'),
              'parent_plan_id': parent['plan_id'], 'plan_id': plan['plan_id'], 'plan_sha256': file_hash(output / 'plan.json'),
              'parent_task_map_sha256': file_hash(output / 'parent-task-map.json'),
              'provider': 'cerebras', 'model': cerebras.MODEL, 'endpoint': cerebras.ENDPOINT,
              'unique_requests': len(tasks), 'primary_questions': 142, 'broader_questions': 185,
              'view_requests': {name: len(v['task_ids']) for name, v in plan['views'].items()},
              'code_sha256': {p.relative_to(ROOT).as_posix(): file_hash(p) for p in code},
              'sampling': 'One observation for every GPT-OSS task through Cerebras; no Groq response reuse',
              'preserved': 'Exact question/passage text, options, evidence hashes, cohorts, reasoning effort, temperature and output ceiling from v1',
              'transport_changes': 'Cerebras model ID/endpoint; reasoning_format=hidden replaces Groq include_reasoning=false',
              'operational_pacing': {'minimum_start_interval_seconds': 1.0, 'max_in_flight': 1,
                                     'http_retries': 3, 'stop_on_persistent_error': True},
              'approval_basis': 'User selected Cerebras, requested connectivity test, and confirmed paid quota after discussing main execution',
              'gemini': 'Paused; no second-model identity or billing change inferred',
              'analysis': 'Retain main-evaluation-v1 outcome definitions and cohort views; report hosting deviation and keep Groq data separate',
              'inference_performed_at_freeze': False}
    write_json(freeze_dir / 'freeze.json', record)
    return record


def verify(freeze_dir, output):
    path = freeze_dir / 'freeze.json'
    record = json.loads(path.read_text())
    for relative, expected in record['code_sha256'].items():
        if file_hash(ROOT / relative) != expected:
            raise ValueError('Frozen code changed: ' + relative)
    for p in [path, ROOT / 'extensions/cerebras.py', Path(__file__).resolve()]:
        if subprocess.check_output(['git', '-C', str(ROOT), 'show', 'HEAD:' + p.relative_to(ROOT).as_posix()]) != p.read_bytes():
            raise ValueError('Commit frozen files before inference: ' + str(p))
    if file_hash(output / 'plan.json') != record['plan_sha256'] or file_hash(output / 'parent-task-map.json') != record['parent_task_map_sha256']:
        raise ValueError('Frozen plan/task mapping changed')
    if file_hash(ROOT / 'research/main-evaluation/v1/freeze.json') != record['parent_freeze_sha256']:
        raise ValueError('Parent freeze changed')
    _, parent, _ = verify_parent(ROOT / 'research/main-evaluation/v1', ROOT / 'runs/main-evaluation-v1')
    plan = json.loads((output / 'plan.json').read_text())
    if plan['tasks'] != [convert_task(t) for t in parent['tasks'] if t['provider'] == 'groq']:
        raise ValueError('Provider conversion differs from frozen parent tasks')
    if digest({k: v for k, v in plan.items() if k != 'plan_id'}) != record['plan_id']:
        raise ValueError('Plan digest changed')
    version = subprocess.check_output(['git', '-C', str(ROOT), 'log', '-1', '--format=%H', '--', path.relative_to(ROOT).as_posix()]).decode().strip()
    return record, plan, version


def execute(freeze_dir, output, live=False, max_calls=None, retry_errors=False):
    record, plan, version = verify(freeze_dir, output)
    if max_calls is not None and max_calls <= 0:
        raise ValueError('max-calls must be positive')
    receipt = {'freeze_git_commit': version, 'freeze_sha256': file_hash(freeze_dir / 'freeze.json'),
               'plan_id': plan['plan_id'], 'plan_sha256': record['plan_sha256']}
    receipt_path = output / 'execution-provenance.json'
    if receipt_path.exists() and json.loads(receipt_path.read_text()) != receipt:
        raise ValueError('Execution provenance changed')
    write_json(receipt_path, receipt)
    path = output / 'responses.jsonl'
    rows = read_jsonl(path) if path.exists() else []
    tasks = {t['task_id']: t for t in plan['tasks']}
    for row in rows:
        task = tasks.get(row['task_id'])
        if task is None or any(row[k] != task[k] for k in ('question_id', 'provider', 'model', 'condition', 'passage_ids', 'evidence_hash')):
            raise ValueError('Prior response does not match the frozen plan')
    latest = {r['task_id']: r for r in rows}
    def progress():
        counts = {'plan_id': plan['plan_id'], 'freeze_git_commit': version,
                  'checked_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  'planned': len(tasks), 'attempted_unique': len(latest), 'saved_attempts': len(rows),
                  'valid': sum(r['status'] == 'ok' for r in latest.values()),
                  'remaining_unattempted': len(tasks) - len(latest),
                  'status_counts': {s: sum(r['status'] == s for r in latest.values()) for s in sorted({r['status'] for r in latest.values()})},
                  'responses_sha256': file_hash(path) if path.exists() else None}
        write_json(output / 'progress.json', counts)
        return counts
    if not live:
        return {'mode': 'dry_run', 'progress': progress()}
    cerebras.load_key(); cerebras.credential()
    lock = output / '.run.lock'
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    calls, previous_start = 0, None
    try:
        with path.open('a') as stream:
            for task in plan['tasks']:
                prior = latest.get(task['task_id'])
                if prior and not (retry_errors and prior['status'] == 'api_error'):
                    continue
                if max_calls is not None and calls >= max_calls:
                    break
                if previous_start is not None:
                    time.sleep(max(0, 1.0 - (time.monotonic() - previous_start)))
                started = previous_start = time.monotonic()
                row = {k: v for k, v in task.items() if k not in ('payload', 'options')}
                row['started_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                raw = None
                try:
                    raw = cerebras.post(task['payload'])
                    row.update(cerebras.extract(raw, task['options']))
                    if row['returned_model'] != cerebras.MODEL:
                        raise RuntimeError('Cerebras returned an unexpected model identifier')
                except (ValueError, TypeError, RuntimeError) as error:
                    row.update(status='api_error', answer=None, error=str(error))
                row.update(raw_response=raw, elapsed_seconds=round(time.monotonic() - started, 3))
                row['correct'] = row.get('answer') == task['gold_answer'] if row['status'] == 'ok' else None
                stream.write(json.dumps(row, ensure_ascii=False) + '\n'); stream.flush(); os.fsync(stream.fileno())
                rows.append(row); latest[row['task_id']] = row; calls += 1
                if calls <= 8 or calls % 25 == 0 or row['status'] != 'ok':
                    print(f'{len(latest)}/{len(tasks)} {task["condition"]}: {row["status"]}', flush=True)
                if calls % 25 == 0:
                    progress()
                if row['status'] == 'api_error':
                    raise RuntimeError(row['error'])
    finally:
        progress(); lock.unlink(missing_ok=True)
    return {'mode': 'live', 'new_calls': calls, 'progress': progress()}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['prepare', 'run'])
    p.add_argument('--freeze-dir', type=Path, default=DEFAULT_FREEZE)
    p.add_argument('--output', type=Path, default=DEFAULT_RUN)
    p.add_argument('--live', action='store_true')
    p.add_argument('--max-calls', type=int)
    p.add_argument('--retry-errors', action='store_true')
    a = p.parse_args()
    result = prepare(a.freeze_dir, a.output) if a.command == 'prepare' else execute(a.freeze_dir, a.output, a.live, a.max_calls, a.retry_errors)
    print(json.dumps(result if a.command == 'run' else {k: result[k] for k in ('version', 'unique_requests', 'view_requests', 'plan_id')}, indent=2))
