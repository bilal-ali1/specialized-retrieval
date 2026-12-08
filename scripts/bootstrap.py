"""Rebuild local research data without API calls or overwriting existing reviews."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def invoke(*args):
    subprocess.run([sys.executable, '-m', 'medqa_eval', *args], cwd=ROOT, check=True)


def verify_splits():
    expected = json.loads((ROOT / 'data/manifests/frozen-question-ids.json').read_text())
    for split, rows in expected.items():
        actual = [json.loads(line) for line in (ROOT / 'data/splits' / f'{split}.jsonl').read_text().splitlines() if line.strip()]
        selected = [{k: q[k] for k in ('id', 'source_split', 'source_row', 'stem_hash')} for q in actual]
        if rows != selected:
            raise ValueError(f'{split} differs from the frozen question-ID manifest; existing work was preserved')
    print('Reconstructed question IDs match the frozen manifests.', flush=True)


def main():
    invoke('download')
    paths = [ROOT / 'data/splits' / f'{s}.jsonl' for s in ('evaluation', 'development', 'pilot')]
    if any(p.exists() for p in paths) and not all(p.exists() for p in paths):
        raise ValueError('Partial split files exist; inspect them before rebuilding to avoid overwriting work')
    if not all(p.exists() for p in paths):
        invoke('prepare')
    verify_splits()
    if not (ROOT / 'data/bm25.sqlite').exists():
        invoke('index')
    for split in ('pilot', 'evaluation', 'development'):
        if not (ROOT / 'data/retrieval' / f'{split}.jsonl').exists():
            invoke('retrieve', '--split', split)
        if not (ROOT / 'data/reviews' / f'{split}.csv').exists():
            invoke('export-review', '--split', split)
    print('Local data, retrieval outputs and review worksheets are ready. No model API calls were made.')


if __name__ == '__main__':
    main()
