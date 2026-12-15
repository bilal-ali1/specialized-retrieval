"""Freeze and evaluate Qwen as the user-approved replacement second model on Cerebras."""
import argparse
import copy
import datetime
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
from extensions import qwen
from extensions.frozen_execution import execute as execute_frozen
from medqa_eval.common import digest, file_hash, write_json
from cerebras_evaluation import verify as verify_parent

DEFAULT_FREEZE = ROOT / 'research/main-evaluation/qwen-v3'
DEFAULT_RUN = ROOT / 'runs/main-evaluation-qwen-v3'


def convert_task(original):
    task = copy.deepcopy(original)
    task.pop('task_id')
    task['model'] = task['payload']['model'] = qwen.MODEL
    task['payload']['reasoning_format'] = 'parsed'
    task['task_id'] = digest(task)
    return task


def prepare(freeze_dir, output):
    if freeze_dir.exists() or output.exists():
        raise ValueError('Use fresh paths; existing freezes and runs are never overwritten')
    parent_freeze, parent, parent_commit = verify_parent(ROOT / 'research/main-evaluation/cerebras-v2', ROOT / 'runs/main-evaluation-cerebras-v2')
    tasks = [convert_task(t) for t in parent['tasks']]
    mapping = {old['task_id']: new['task_id'] for old, new in zip(parent['tasks'], tasks)}
    plan = {'split': 'evaluation-qwen-v3', 'providers': ['cerebras'], 'models': {'cerebras': qwen.MODEL},
            'conditions': parent['conditions'], 'questions': parent['questions'], 'source_hash': parent['source_hash'],
            'settings': {'temperature': 1.0, 'reasoning_effort': 'low', 'reasoning_format': 'parsed', 'max_output_tokens': 4096},
            'tasks': tasks, 'parent_plan_id': parent['plan_id'], 'parent_freeze_git_commit': parent_commit,
            'views': {name: {'task_ids': [mapping[tid] for tid in v['task_ids']]} for name, v in parent['views'].items()}}
    plan['plan_id'] = digest(plan)
    if len(tasks) != 1351 or len({t['task_id'] for t in tasks}) != 1351:
        raise ValueError('Unexpected task count')
    freeze_dir.mkdir(parents=True); output.mkdir(parents=True)
    write_json(output / 'plan.json', plan); write_json(output / 'parent-task-map.json', mapping)
    code = [Path(__file__).resolve(), ROOT / 'extensions/qwen.py', ROOT / 'extensions/frozen_execution.py',
            *sorted((ROOT / 'medqa_eval').glob('*.py'))]
    record = {'version': 'qwen-v3', 'model': qwen.MODEL, 'provider': 'cerebras',
              'created_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'parent_freeze_git_commit': parent_commit,
              'parent_freeze_sha256': file_hash(ROOT / 'research/main-evaluation/cerebras-v2/freeze.json'),
              'parent_plan_id': parent['plan_id'], 'plan_id': plan['plan_id'],
              'plan_sha256': file_hash(output / 'plan.json'), 'parent_task_map_sha256': file_hash(output / 'parent-task-map.json'),
              'protocol_sha256': file_hash(ROOT / 'docs/qwen-second-model-v3.md'),
              'code_sha256': {p.relative_to(ROOT).as_posix(): file_hash(p) for p in code},
              'unique_requests': len(tasks), 'primary_questions': 142, 'broader_questions': 185,
              'view_requests': {name: len(v['task_ids']) for name, v in plan['views'].items()},
              'settings': plan['settings'], 'operational_pacing': {'minimum_start_interval_seconds': 2.0, 'max_in_flight': 1, 'http_retries': 3},
              'approval_basis': 'User approved replacing Gemini with Qwen 3.8 27B via Cerebras: lets do it, 2026-12-15',
              'model_selection_basis': 'Shared API availability, billing access and cost; GPT-OSS results were already visible; no Qwen research outputs used for selection',
              'preserved': 'Exact benchmark instructions, question/options/passage text, evidence hashes, cohort/view membership, filters/thresholds and output ceiling',
              'differences': 'Second model is Qwen 27B, not Gemini; parsed reasoning transport, low model-native effort; no claim of matched reasoning compute or model size',
              'inference_performed_at_freeze': False}
    write_json(freeze_dir / 'freeze.json', record)
    return record


def verify(freeze_dir, output):
    path = freeze_dir / 'freeze.json'; record = json.loads(path.read_text())
    for relative, expected in record['code_sha256'].items():
        if file_hash(ROOT / relative) != expected:
            raise ValueError('Frozen code changed: ' + relative)
    protocol = ROOT / 'docs/qwen-second-model-v3.md'
    if file_hash(protocol) != record['protocol_sha256']:
        raise ValueError('Frozen protocol changed')
    for p in [path, protocol, Path(__file__).resolve(), ROOT / 'extensions/qwen.py', ROOT / 'extensions/frozen_execution.py']:
        if subprocess.check_output(['git', '-C', str(ROOT), 'show', 'HEAD:' + p.relative_to(ROOT).as_posix()]) != p.read_bytes():
            raise ValueError('Commit freeze/code before inference: ' + str(p))
    if file_hash(output / 'plan.json') != record['plan_sha256'] or file_hash(output / 'parent-task-map.json') != record['parent_task_map_sha256']:
        raise ValueError('Frozen plan/task map changed')
    if file_hash(ROOT / 'research/main-evaluation/cerebras-v2/freeze.json') != record['parent_freeze_sha256']:
        raise ValueError('Parent freeze changed')
    _, parent, _ = verify_parent(ROOT / 'research/main-evaluation/cerebras-v2', ROOT / 'runs/main-evaluation-cerebras-v2')
    plan = json.loads((output / 'plan.json').read_text())
    if plan['tasks'] != [convert_task(t) for t in parent['tasks']]:
        raise ValueError('Qwen inputs differ from frozen parent conversion')
    if digest({k: v for k, v in plan.items() if k != 'plan_id'}) != record['plan_id']:
        raise ValueError('Plan digest changed')
    version = subprocess.check_output(['git', '-C', str(ROOT), 'log', '-1', '--format=%H', '--', path.relative_to(ROOT).as_posix()]).decode().strip()
    return record, plan, version


def execute(freeze_dir, output, live=False, max_calls=None, retry_errors=False):
    return execute_frozen(freeze_dir, output, live, max_calls, retry_errors, verify_fn=verify, adapter=qwen)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['prepare', 'run'])
    p.add_argument('--freeze-dir', type=Path, default=DEFAULT_FREEZE)
    p.add_argument('--output', type=Path, default=DEFAULT_RUN)
    p.add_argument('--live', action='store_true'); p.add_argument('--max-calls', type=int)
    p.add_argument('--retry-errors', action='store_true'); a = p.parse_args()
    result = prepare(a.freeze_dir, a.output) if a.command == 'prepare' else execute(a.freeze_dir, a.output, a.live, a.max_calls, a.retry_errors)
    print(json.dumps(result if a.command == 'run' else {k: result[k] for k in ('version', 'unique_requests', 'view_requests', 'plan_id')}, indent=2))
