import csv
import json
import random
from pathlib import Path

from .common import digest, read_jsonl, write_jsonl
from .retrieval import Retriever

CURATED = ('verified', 'irrelevant', 'conflicting')
FIELDS = ['question_id', 'condition', 'passage_ids', 'status', 'reviewer', 'rationale',
          'applicability_difference', 'source_checked', 'question', 'options', 'gold_answer',
          'candidate_passages']


def export_review(root, split):
    root = Path(root)
    path = root / 'reviews' / f'{split}.csv'
    if path.exists():
        raise ValueError(f'Review file exists; preserve annotations: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    retriever = Retriever(root / 'bm25.sqlite')
    rows = []
    try:
        ids = [r[0] for r in retriever.conn.execute('SELECT id FROM passages ORDER BY id')]
        for q in read_jsonl(root / 'splits' / f'{split}.jsonl'):
            candidates = retriever.search(q, 12)
            # Low-ranked/random candidates are suggestions only, never validated labels.
            rng = random.Random(int(digest(q['id'])[:16], 16))
            extra = [retriever.get(pid) for pid in rng.sample(ids, 3)]
            for condition in CURATED:
                suggestions = extra if condition == 'irrelevant' else candidates
                rows.append({'question_id': q['id'], 'condition': condition,
                             'passage_ids': '', 'status': 'pending', 'reviewer': '', 'rationale': '',
                             'applicability_difference': '', 'source_checked': '',
                             'question': q['question'], 'options': json.dumps(q['options']),
                             'gold_answer': q['answer'], 'candidate_passages': json.dumps(suggestions, ensure_ascii=False)})
        with path.open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
    finally:
        retriever.close()
    return {'review_file': str(path), 'pending_rows': len(rows)}


def validate_review(row, retriever):
    if row['condition'] not in CURATED:
        raise ValueError('Unknown evidence condition')
    if row['status'] != 'approved' or not row['reviewer'].strip() or not row['rationale'].strip():
        raise ValueError('Approval, reviewer, and rationale are required')
    if row['source_checked'].lower().strip() != 'yes':
        raise ValueError('Source authenticity must be checked')
    if row['condition'] == 'conflicting' and not row['applicability_difference'].strip():
        raise ValueError('Conflicting evidence requires a clinical applicability difference')
    ids = [x.strip() for x in row['passage_ids'].split(';') if x.strip()]
    if len(ids) != 3 or len(set(ids)) != 3:
        raise ValueError('Select exactly three distinct original passages, separated by semicolons')
    return [retriever.get(pid) for pid in ids]


def import_review(root, split):
    root = Path(root)
    questions = {q['id'] for q in read_jsonl(root / 'splits' / f'{split}.jsonl')}
    rows, seen = [], set()
    retriever = Retriever(root / 'bm25.sqlite')
    try:
        with (root / 'reviews' / f'{split}.csv').open(newline='') as f:
            for row in csv.DictReader(f):
                key = (row['question_id'], row['condition'])
                if key in seen or row['question_id'] not in questions or row['condition'] not in CURATED:
                    raise ValueError(f'Duplicate or unknown review row: {key}')
                seen.add(key)
                if row['status'] != 'approved':
                    continue
                rows.append({'question_id': row['question_id'], 'condition': row['condition'],
                             'passages': validate_review(row, retriever),
                             'reviewer': row['reviewer'], 'rationale': row['rationale'],
                             'applicability_difference': row['applicability_difference']})
    finally:
        retriever.close()
    write_jsonl(root / 'evidence' / f'{split}.jsonl', rows)
    return {'approved_bundles': len(rows), 'possible_bundles': len(questions) * 3}
