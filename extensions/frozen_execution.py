"""Shared executor for newly frozen model extensions; historical runners remain unchanged."""
import datetime
import json
import os
import time
from medqa_eval.common import file_hash, read_jsonl, write_json


def execute(freeze_dir, output, live=False, max_calls=None, retry_errors=False, *, verify_fn, adapter):
    record, plan, version = verify_fn(freeze_dir, output)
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
    adapter.load_key(); adapter.credential()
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
                    time.sleep(max(0, record["operational_pacing"]["minimum_start_interval_seconds"] - (time.monotonic() - previous_start)))
                started = previous_start = time.monotonic()
                row = {k: v for k, v in task.items() if k not in ('payload', 'options')}
                row['started_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                raw = None
                try:
                    raw = adapter.post(task['payload'])
                    row.update(adapter.extract(raw, task['options']))
                    if row['returned_model'] != adapter.MODEL:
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

