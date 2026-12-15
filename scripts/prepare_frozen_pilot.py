"""Verify a committed pilot manifest and prepare isolated inputs; never call model APIs."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from medqa_eval.common import file_hash, read_jsonl, write_json, write_jsonl
from medqa_eval.evidence import CURATED, validate_review
from medqa_eval.retrieval import Retriever
from medqa_eval.runner import make_plan, run


def prepare(manifest, data, output):
    manifest, data, output = Path(manifest).resolve(), Path(data).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError('Choose a new output directory; frozen inputs are never overwritten')
    freeze = json.loads(manifest.with_name('freeze.json').read_text())
    if file_hash(manifest) != freeze['manifest_sha256']:
        raise ValueError('Manifest hash differs from the frozen version')
    relative = manifest.relative_to(ROOT).as_posix()
    git = lambda *args: subprocess.check_output(['git', '-C', str(ROOT), *args])
    committed = git('show', 'HEAD:' + relative)
    if committed != manifest.read_bytes():
        raise ValueError('Manifest must match the committed bytes before preparing inputs')
    if git('show', 'HEAD:' + manifest.with_name('freeze.json').relative_to(ROOT).as_posix()) != manifest.with_name('freeze.json').read_bytes():
        raise ValueError('Freeze record must match the committed bytes')
    version = git('log', '-1', '--format=%H', '--', relative).decode().strip()
    if not version:
        raise ValueError('No committed manifest version found')
    for name, expected in freeze['source_sha256'].items():
        if file_hash(data / name) != expected:
            raise ValueError('Frozen source changed: ' + name)
    rows = list(csv.DictReader(io.StringIO(manifest.read_text(encoding='utf-8-sig'))))
    questions = read_jsonl(data / 'splits/pilot.jsonl')
    allowed = {q['id'] for q in questions}
    keys = [(r['question_id'], r['condition']) for r in rows]
    selected = {qid for qid, _ in keys}
    if (len(keys) != len(set(keys)) or not selected <= allowed or
            set(keys) != {(qid, c) for qid in selected for c in CURATED}):
        raise ValueError('Manifest must contain complete, distinct three-condition bundles for known pilot questions')
    if [q['id'] for q in questions if q['id'] in selected] != freeze['included_question_ids']:
        raise ValueError('Question membership differs from freeze record')
    evidence = []
    retriever = Retriever(data / 'bm25.sqlite')
    try:
        for row in rows:
            passages = validate_review(row, retriever)
            evidence.append({'question_id': row['question_id'], 'condition': row['condition'],
                             'passages': passages,
                             'reviewer': row['reviewer'], 'rationale': row['rationale'],
                             'applicability_difference': row['applicability_difference'],
                             'annotation_metadata': row})
    finally:
        retriever.close()
    inputs = output / 'inputs'
    write_jsonl(inputs / 'splits/pilot.jsonl', [q for q in questions if q['id'] in selected])
    write_jsonl(inputs / 'retrieval/pilot.jsonl',
                [r for r in read_jsonl(data / 'retrieval/pilot.jsonl') if r['question_id'] in selected])
    write_jsonl(inputs / 'evidence/pilot.jsonl', evidence)
    plan = make_plan(inputs, 'pilot', ['baseline', 'standard_rag', *CURATED], ['gemini', 'groq'])
    result = run(plan, output / 'experiment', live=False)
    receipt = {'manifest_git_commit': version, 'preparation_git_commit': git('rev-parse', 'HEAD').decode().strip(),
               'manifest_sha256': file_hash(manifest), 'freeze_record_sha256': file_hash(manifest.with_name('freeze.json')),
               'plan_id': plan['plan_id'], 'plan_sha256': file_hash(output / 'experiment/plan.json'),
               'source_hash': plan['source_hash'], 'questions': len(selected), 'bundles': len(rows),
               'planned_calls': len(plan['tasks']), 'models': plan['models'], 'inference_performed': False,
               'inputs_sha256': {str(p.relative_to(inputs)): file_hash(p) for p in sorted(inputs.rglob('*.jsonl'))}}
    write_json(output / 'provenance.json', receipt)
    return {**result, 'manifest_git_commit': version, 'provenance': str(output / 'provenance.json')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--data-dir', type=Path, default=Path('data'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.manifest, args.data_dir, args.output), indent=2))


if __name__ == '__main__':
    main()
