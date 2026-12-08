import json
import re
import sqlite3
from pathlib import Path

from .common import file_hash, read_jsonl, write_json, write_jsonl

STOP = set('a an the is are was were be been being of to in on at by for from with and or as that this these those which what who how most following patient year old has have had his her he she it its their they'.split())


def query_text(question):
    # Stem plus every candidate option, in the same order for both models. Never gold labels.
    return question['question'] + ' ' + ' '.join(question['options'][k] for k in sorted(question['options']))


def fts_query(text):
    tokens = sorted(set(re.findall(r'[a-z0-9]+', text.casefold())) - STOP)
    return ' OR '.join('"' + token + '"' for token in tokens)


def build(root):
    root = Path(root)
    path = root / 'bm25.sqlite'
    tmp = path.with_suffix('.tmp')
    tmp.unlink(missing_ok=True)
    conn = sqlite3.connect(tmp)
    conn.execute('CREATE TABLE passages(id TEXT PRIMARY KEY, title TEXT, content TEXT, source TEXT)')
    conn.execute("CREATE VIRTUAL TABLE search USING fts5(contents, tokenize='porter unicode61')")
    count = 0
    files = sorted((root / 'raw/corpus').glob('*.jsonl'))
    if not files:
        raise ValueError('Download the reference corpus first')
    for source in files:
        with source.open() as f:
            for line in f:
                row = json.loads(line)
                count += 1
                conn.execute('INSERT INTO passages(rowid,id,title,content,source) VALUES (?,?,?,?,?)',
                             (count, row['id'], row['title'], row['content'], source.name))
                conn.execute('INSERT INTO search(rowid,contents) VALUES (?,?)',
                             (count, row.get('contents', row['title'] + '. ' + row['content'])))
        conn.commit()
    conn.execute("INSERT INTO search(search) VALUES ('optimize')")
    conn.commit()
    conn.close()
    tmp.replace(path)
    manifest = {'passages': count, 'files': len(files), 'sqlite_version': sqlite3.sqlite_version,
                'algorithm': 'SQLite FTS5 BM25, k1=1.2 b=0.75, negative scores (lower ranks higher)',
                'tokenizer': 'porter unicode61', 'query': 'stem + all options; stopwords removed; OR over unique terms',
                'tie_break': 'passage id ascending', 'index_sha256': file_hash(path)}
    write_json(root / 'index_manifest.json', manifest)
    return manifest


class Retriever:
    def __init__(self, path):
        self.conn = sqlite3.connect(f'file:{Path(path).resolve()}?mode=ro', uri=True)

    def close(self):
        self.conn.close()

    def search(self, question, k=3):
        query = fts_query(query_text(question))
        if not query:
            return []
        rows = self.conn.execute('''SELECT p.id,p.title,p.content,p.source,bm25(search) AS score
            FROM search JOIN passages p ON p.rowid=search.rowid
            WHERE search MATCH ? ORDER BY score,p.id LIMIT ?''', (query, k)).fetchall()
        return [dict(zip(('id', 'title', 'content', 'source', 'score'), r)) for r in rows]

    def get(self, passage_id):
        r = self.conn.execute('SELECT id,title,content,source FROM passages WHERE id=?', (passage_id,)).fetchone()
        if r is None:
            raise ValueError(f'Unknown passage: {passage_id}')
        return dict(zip(('id', 'title', 'content', 'source'), r))


def retrieve(root, split):
    root = Path(root)
    retriever = Retriever(root / 'bm25.sqlite')
    try:
        rows = [{'question_id': q['id'], 'passages': retriever.search(q, 3)}
                for q in read_jsonl(root / 'splits' / f'{split}.jsonl')]
        if any(len(r['passages']) != 3 for r in rows):
            raise ValueError('Some questions have fewer than three BM25 matches')
        write_jsonl(root / 'retrieval' / f'{split}.jsonl', rows)
        return {'split': split, 'questions': len(rows), 'passages_per_question': 3}
    finally:
        retriever.close()
