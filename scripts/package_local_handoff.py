"""Package local labels and frozen runs for private transfer, excluding keys and render caches."""
import argparse
import datetime
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from medqa_eval.common import file_hash, write_json

DIRECTORIES = ['data/reviews', 'data/evidence', 'data/filter',
               'runs/pilot-evidence-v1-prepared', 'runs/main-evaluation-v1',
               'runs/main-evaluation-cerebras-v2', 'runs/main-evaluation-qwen-v3']


def package(output, inventory):
    if output.exists() or inventory.exists():
        raise ValueError('Choose new archive/inventory paths; preserve prior snapshots')
    files = []
    for name in DIRECTORIES:
        directory = ROOT / name
        if not directory.is_dir(): raise ValueError('Missing required handoff directory: ' + name)
        if any(directory.rglob('.run.lock')): raise ValueError('A run is locked; wait before packaging')
        for p in directory.rglob('*'):
            if p.is_file() and 'analysis' not in p.relative_to(directory).parts:
                relative = p.relative_to(ROOT)
                if p.name.startswith('.env') or p.suffix in ('.key', '.pem'):
                    raise ValueError('Credential-like filename in transfer roots')
                files.append((p, relative.as_posix(), file_hash(p)))
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z:
        for p, relative, digest in sorted(files): z.write(p, relative)
    output.chmod(0o600)
    if any(file_hash(p) != digest for p, relative, digest in files):
        raise ValueError('Source files changed during packaging; archive is not a consistent snapshot')
    with zipfile.ZipFile(output) as z:
        if z.testzip() is not None: raise ValueError('Archive failed integrity check')
    record = {'archive_filename': output.name, 'archive_sha256': file_hash(output), 'bytes': output.stat().st_size,
              'created_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'git_commit_at_packaging': subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD']).decode().strip(),
              'files_sha256': {relative: digest for p, relative, digest in sorted(files)},
              'excluded': 'API keys/.env; corpus/index downloads; analysis duplicates, dependencies and render caches',
              'storage': 'Private transfer archive only; do not upload full-text/raw logs to GitHub',
              'restore': 'Clone current repo; reconstruct sources with bootstrap if needed; back up existing local edits; extract at repo root; verify archived hashes before any resume'}
    write_json(inventory, record)
    print(json.dumps({'archive': str(output), 'files': len(files), 'bytes': output.stat().st_size, 'sha256': record['archive_sha256']}, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--inventory', type=Path, required=True)
    a = p.parse_args(); package(a.output, a.inventory)
