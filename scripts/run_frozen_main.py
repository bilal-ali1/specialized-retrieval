"""Verify the committed main freeze and execute/resume its saved plan; live use is explicit."""
import argparse
import datetime
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from medqa_eval.common import digest, file_hash, read_jsonl, write_json
from medqa_eval.runner import run


def verify(freeze_dir, output):
    freeze_dir, output = Path(freeze_dir).resolve(), Path(output).resolve()
    path = freeze_dir / 'freeze.json'
    freeze = json.loads(path.read_text())
    tracked = [path, ROOT / 'docs/main-evaluation-v1.md', ROOT / 'scripts/prepare_main_evaluation.py', Path(__file__).resolve(),
               *[freeze_dir / name for name in freeze['public_files_sha256']]]
    for p in tracked:
        relative = p.relative_to(ROOT).as_posix()
        if subprocess.check_output(['git', '-C', str(ROOT), 'show', 'HEAD:' + relative]) != p.read_bytes():
            raise ValueError('Frozen tracked file differs from Git: ' + relative)
    for name, expected in freeze['public_files_sha256'].items():
        if file_hash(freeze_dir / name) != expected:
            raise ValueError('Frozen public artifact changed: ' + name)
    if file_hash(ROOT / 'docs/main-evaluation-v1.md') != freeze['protocol_sha256'] or file_hash(ROOT / 'scripts/prepare_main_evaluation.py') != freeze['preparer_sha256']:
        raise ValueError('Protocol/preparer hash mismatch')
    for name, expected in freeze['local_files_sha256'].items():
        if file_hash(output / name) != expected:
            raise ValueError('Frozen local artifact changed: ' + name)
    source_hash = digest({p.name: file_hash(p) for p in sorted((ROOT / 'medqa_eval').glob('*.py'))})
    if source_hash != freeze['source_hash']:
        raise ValueError('Core inference implementation changed; use a new run version')
    plan = json.loads((output / 'experiment/plan.json').read_text())
    if plan['plan_id'] != freeze['plan_id'] or digest({k: v for k, v in plan.items() if k != 'plan_id'}) != plan['plan_id']:
        raise ValueError('Saved plan ID/hash mismatch')
    if len(plan['tasks']) != freeze['unique_requests'] or len({t['task_id'] for t in plan['tasks']}) != len(plan['tasks']):
        raise ValueError('Task membership/count mismatch')
    version = subprocess.check_output(['git', '-C', str(ROOT), 'log', '-1', '--format=%H', '--', path.relative_to(ROOT).as_posix()]).decode().strip()
    return freeze, plan, version


def execute(freeze_dir, output, live=False, max_calls=None, retry_errors=False):
    freeze, plan, version = verify(freeze_dir, output)
    output = Path(output)
    provenance = {'freeze_git_commit': version, 'freeze_sha256': file_hash(Path(freeze_dir) / 'freeze.json'),
                  'plan_id': plan['plan_id'], 'plan_sha256': file_hash(output / 'experiment/plan.json'),
                  'source_hash': freeze['source_hash'], 'frozen_unique_requests': len(plan['tasks'])}
    receipt = output / 'execution-provenance.json'
    if receipt.exists():
        if json.loads(receipt.read_text()) != provenance:
            raise ValueError('Execution provenance changed')
    else:
        write_json(receipt, provenance)
    result = run(plan, output / 'experiment', live=live, max_calls=max_calls, retry_errors=retry_errors, pause=30)
    responses = output / 'experiment/responses.jsonl'
    rows = read_jsonl(responses) if responses.exists() else []
    allowed = {t['task_id']: t for t in plan['tasks']}
    for row in rows:
        if row['task_id'] not in allowed:
            raise ValueError('Response outside frozen plan')
        task = allowed[row['task_id']]
        if any(row[k] != task[k] for k in ('question_id', 'condition', 'provider', 'model', 'passage_ids', 'evidence_hash')):
            raise ValueError('Saved response metadata mismatch')
    latest = {r['task_id']: r for r in rows}
    progress = {'plan_id': plan['plan_id'], 'freeze_git_commit': version,
                'checked_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                'saved_attempts': len(rows), 'completed_unique_tasks': len(latest),
                'valid_tasks': sum(r['status'] == 'ok' for r in latest.values()),
                'remaining_unattempted': len(plan['tasks']) - len(latest),
                'views': {name: {'planned': len(view['task_ids']), 'attempted': sum(tid in latest for tid in view['task_ids'])}
                          for name, view in plan['views'].items()},
                'responses_sha256': file_hash(responses) if responses.exists() else None}
    write_json(output / 'progress.json', progress)
    return {**result, 'progress': progress}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--freeze-dir', type=Path, default=Path('research/main-evaluation/v1'))
    parser.add_argument('--output', type=Path, default=Path('runs/main-evaluation-v1'))
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--max-calls', type=int)
    parser.add_argument('--retry-errors', action='store_true')
    args = parser.parse_args()
    print(json.dumps(execute(args.freeze_dir, args.output, args.live, args.max_calls, args.retry_errors), indent=2))
