import concurrent.futures
import json
import random
import re
import shutil
import urllib.request
from pathlib import Path

from .common import digest, file_hash, read_jsonl, write_json, write_jsonl

QA_REPO = 'GBaker/MedQA-USMLE-4-options'
QA_REV = '0fb93dd23a7339b6dcd27e241cb9b5eca62d4d18'
CORPUS_REPO = 'MedRAG/textbooks'
CORPUS_REV = '9c72838920a1323ffa867467d3f7aa7b36b0f994'


def download(url, path, expected_hash=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or (expected_hash and file_hash(path) != expected_hash):
        tmp = path.with_suffix(path.suffix + '.part')
        with urllib.request.urlopen(url, timeout=120) as response, tmp.open('wb') as f:
            shutil.copyfileobj(response, f)
        if expected_hash and file_hash(tmp) != expected_hash:
            tmp.unlink()
            raise ValueError(f'Checksum mismatch: {path.name}')
        tmp.replace(path)
    return {'url': url, 'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def fetch(root):
    root = Path(root)
    jobs = []
    for split in ('train', 'test'):
        name = f'phrases_no_exclude_{split}.jsonl'
        jobs.append((f'https://huggingface.co/datasets/{QA_REPO}/resolve/{QA_REV}/{name}', root / 'raw/medqa' / name, None))
    listing = json.load(urllib.request.urlopen(
        f'https://huggingface.co/api/datasets/{CORPUS_REPO}/tree/{CORPUS_REV}/chunk', timeout=60))
    for item in listing:
        if item['path'].endswith('.jsonl'):
            jobs.append((f"https://huggingface.co/datasets/{CORPUS_REPO}/resolve/{CORPUS_REV}/{item['path']}",
                         root / 'raw/corpus' / Path(item['path']).name, item.get('lfs', {}).get('oid')))
    jobs.extend((f'https://huggingface.co/datasets/{repo}/resolve/{rev}/README.md',
                 root / 'raw' / folder / 'SOURCE_README.md', None)
                for repo, rev, folder in ((QA_REPO, QA_REV, 'medqa'), (CORPUS_REPO, CORPUS_REV, 'corpus')))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        files = list(pool.map(lambda args: download(*args), jobs))
    manifest = {'medqa_repository': QA_REPO, 'medqa_revision': QA_REV,
                'corpus_repository': CORPUS_REPO, 'corpus_revision': CORPUS_REV,
                'files': files}
    write_json(root / 'source_manifest.json', manifest)
    return {'downloaded_files': len(files)}


def normalized_stem(q):
    return re.sub(r'\W+', ' ', q['question'].casefold()).strip()


def normalize(rows, split):
    output = []
    for i, q in enumerate(rows):
        if set(q['options']) != set('ABCD') or q['answer_idx'] not in q['options']:
            raise ValueError(f'Invalid answer options at {split}:{i}')
        if q['options'][q['answer_idx']] != q['answer']:
            raise ValueError(f'Answer text disagrees with key at {split}:{i}')
        output.append({'id': f'medqa-us-{split}-{i:05d}', 'source_split': split, 'source_row': i,
                       'question': q['question'], 'options': q['options'], 'answer': q['answer_idx'],
                       'meta_info': q.get('meta_info'), 'stem_hash': digest(normalized_stem(q))})
    return output


def prepare(root, seed=2952, eval_size=200, dev_size=500, pilot_size=10):
    root = Path(root)
    train = normalize(read_jsonl(root / 'raw/medqa/phrases_no_exclude_train.jsonl'), 'train')
    test = normalize(read_jsonl(root / 'raw/medqa/phrases_no_exclude_test.jsonl'), 'test')
    # Exclude every test stem from development, not just the sampled evaluation set.
    test_stems = {q['stem_hash'] for q in test}
    seen = set()
    eligible_test = []
    excluded_images = 0
    for q in test:
        if re.search(r'\b(image|figure|photograph|shown below|shown above)\b', q['question'], re.I):
            excluded_images += 1
            continue
        if q['stem_hash'] not in seen:
            eligible_test.append(q)
            seen.add(q['stem_hash'])
    seen = set(test_stems)
    eligible_train = []
    for q in train:
        if q['stem_hash'] not in seen and not re.search(r'\b(image|figure|photograph|shown below|shown above)\b', q['question'], re.I):
            eligible_train.append(q)
            seen.add(q['stem_hash'])
    if not (0 < eval_size <= len(eligible_test) and 0 < pilot_size < dev_size <= len(eligible_train)):
        raise ValueError('Split sizes exceed eligible questions or leave no development holdout')
    evaluation = random.Random(seed).sample(eligible_test, eval_size)
    development = random.Random(seed + 1).sample(eligible_train, dev_size)
    pilot, development = development[:pilot_size], development[pilot_size:]
    for name, rows in [('evaluation', evaluation), ('development', development), ('pilot', pilot)]:
        write_jsonl(root / 'splits' / f'{name}.jsonl', rows)
    manifest = {'seed': seed, 'sampling': 'uniform without replacement, source order preserved before sampling',
                'evaluation': len(evaluation), 'development': len(development), 'pilot': len(pilot),
                'raw_train': len(train), 'raw_test': len(test),
                'test_image_keyword_exclusions': excluded_images,
                'image_screen': 'Conservative keyword heuristic; manual review still required',
                'disjointness': 'Normalized question stem exact hashes; near-duplicates not automatically excluded',
                'split_sha256': {p.stem: file_hash(p) for p in sorted((root / 'splits').glob('*.jsonl'))}}
    write_json(root / 'split_manifest.json', manifest)
    return manifest
