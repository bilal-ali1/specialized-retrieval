"""Low-label evidence filter (H3): predicts whether a retrieved passage is useful for a question.

Standard library only. Features never use the gold answer. IDF statistics come from
development-split passages so the evaluation split never influences training.
"""
import csv
import json
import math
import random
import re
from pathlib import Path

from .common import digest, read_jsonl, write_json

STOP = set('''the and for with that this from are was were has have had not but his her its they them their
which who what when where how than then into over under about after before during while also may can
will would should could most more such other these those there here been being each any all one two
patient patients following likely shows showed show year old years man woman boy girl day days week
weeks month months history examination physical temperature pulse blood pressure respirations min
normal is be of to in on at by or an as a it he she'''.split())
VIGNETTE = re.compile(r'\b\d{1,3}-year-old\b|patient presentation|focused history|presents (to|with)', re.I)
FEATURES = ['inv_rank', 'rel_score', 'stem_overlap', 'ask_overlap', 'max_option_overlap',
            'option_margin', 'options_mentioned', 'tfidf_cosine', 'vignette', 'log_length']


def tokens(text):
    return [t for t in re.findall(r'[a-z][a-z0-9\-]{2,}', text.lower()) if t not in STOP]


def build_idf(passages):
    df, n = {}, 0
    for p in passages:
        n += 1
        for t in set(tokens(p['content'])):
            df[t] = df.get(t, 0) + 1
    return {'n': n, 'df': df}


def idf_of(idf, term):
    return math.log((idf['n'] + 1) / (idf['df'].get(term, 0) + 1)) + 1


def weighted_overlap(query, passage_set, idf):
    terms = set(query)
    total = sum(idf_of(idf, t) for t in terms)
    return sum(idf_of(idf, t) for t in terms if t in passage_set) / total if total else 0.0


def tfidf(tokens_, idf):
    vec = {}
    for t in tokens_:
        vec[t] = vec.get(t, 0) + 1
    return {t: c * idf_of(idf, t) for t, c in vec.items()}


def cosine(a, b):
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na, nb = math.sqrt(sum(v * v for v in a.values())), math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def features(question, passages, idf):
    """One feature vector per retrieved passage, in retrieval order."""
    stem = tokens(question['question'])
    sentences = re.split(r'(?<=[.?!])\s+', question['question'].strip())
    ask = tokens(sentences[-1]) if sentences else stem
    options = [tokens(question['options'][k]) for k in sorted(question['options'])]
    qvec = tfidf(stem + [t for o in options for t in o], idf)
    best = min(p.get('score', 0.0) for p in passages) if passages else 0.0
    rows = []
    for rank, p in enumerate(passages, 1):
        ptoks = tokens(p['content'])
        pset = set(ptoks)
        opt = sorted((weighted_overlap(o, pset, idf) for o in options if o), reverse=True) or [0.0]
        rows.append({
            'inv_rank': 1.0 / rank,
            'rel_score': (p.get('score', 0.0) / best) if best else 0.0,
            'stem_overlap': weighted_overlap(stem, pset, idf),
            'ask_overlap': weighted_overlap(ask, pset, idf),
            'max_option_overlap': opt[0],
            'option_margin': opt[0] - (opt[1] if len(opt) > 1 else 0.0),
            'options_mentioned': sum(o >= 0.5 for o in opt) / len(options),
            'tfidf_cosine': cosine(qvec, tfidf(ptoks, idf)),
            'vignette': 1.0 if VIGNETTE.search(p['content'][:300]) else 0.0,
            'log_length': math.log(1 + len(ptoks)),
        })
    return [[r[f] for f in FEATURES] for r in rows]


def sigmoid(z):
    return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))


def fit(x, y, l2=1.0, lr=0.1, steps=3000):
    """Class-balanced, L2-regularized logistic regression by batch gradient descent."""
    if not x or len(set(y)) < 2:
        raise ValueError('Training data must contain both useful and not-useful examples')
    k, n = len(x[0]), len(x)
    mean = [sum(r[j] for r in x) / n for j in range(k)]
    std = [math.sqrt(sum((r[j] - mean[j]) ** 2 for r in x) / n) or 1.0 for j in range(k)]
    xs = [[(r[j] - mean[j]) / std[j] for j in range(k)] for r in x]
    pos = sum(y)
    weight = {1: n / (2 * pos), 0: n / (2 * (n - pos))}
    w, b = [0.0] * k, 0.0
    for _ in range(steps):
        gw, gb = [l2 * wj / n for wj in w], 0.0
        for r, t in zip(xs, y):
            err = weight[t] * (sigmoid(sum(a * c for a, c in zip(w, r)) + b) - t) / n
            gb += err
            for j in range(k):
                gw[j] += err * r[j]
        w = [wj - lr * g for wj, g in zip(w, gw)]
        b -= lr * gb
    return {'features': FEATURES, 'mean': mean, 'std': std, 'weights': w, 'bias': b, 'threshold': 0.5}


def predict(model, rows):
    out = []
    for r in rows:
        z = model['bias'] + sum(w * (v - m) / s for w, v, m, s in
                                zip(model['weights'], r, model['mean'], model['std']))
        out.append(sigmoid(z))
    return out


def load_labels(path):
    with open(path, newline='') as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        if r['label'] not in ('0', '1') or r['set'] not in ('train', 'test'):
            raise ValueError(f'Bad label row: {r["question_id"]}/{r["passage_id"]}')
    return rows


def budget_subset(rows, budget, seed=2952):
    """Nested, label-stratified subsets: the 25-pair set is inside the 50, which is inside the 100."""
    if budget > len(rows):
        raise ValueError(f'Budget {budget} exceeds {len(rows)} training pairs')
    rng = random.Random(seed)
    pos = [r for r in rows if r['label'] == '1']
    neg = [r for r in rows if r['label'] == '0']
    rng.shuffle(pos)
    rng.shuffle(neg)
    n_pos = max(2, round(budget * len(pos) / len(rows)))
    return pos[:n_pos] + neg[:budget - n_pos]


def matrix(root, rows, idf):
    root = Path(root)
    qs = {q['id']: q for q in read_jsonl(root / 'splits' / 'development.jsonl')}
    ret = {r['question_id']: r['passages'] for r in read_jsonl(root / 'retrieval' / 'development.jsonl')}
    cache, x = {}, []
    for r in rows:
        qid = r['question_id']
        if qid not in cache:
            cache[qid] = {p['id']: f for p, f in zip(ret[qid], features(qs[qid], ret[qid], idf))}
        if r['passage_id'] not in cache[qid]:
            raise ValueError(f'Labeled passage not in frozen retrieval: {qid}/{r["passage_id"]}')
        x.append(cache[qid][r['passage_id']])
    return x, [int(r['label']) for r in rows]


def metrics(y, p, threshold=0.5):
    pred = [int(v >= threshold) for v in p]
    tp = sum(a and b for a, b in zip(pred, y))
    fp = sum(a and not b for a, b in zip(pred, y))
    fn = sum(not a and b for a, b in zip(pred, y))
    tn = len(y) - tp - fp - fn
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else 0.0
    pos = [v for v, t in zip(p, y) if t]
    neg = [v for v, t in zip(p, y) if not t]
    auc = (sum((a > b) + 0.5 * (a == b) for a in pos for b in neg) / (len(pos) * len(neg))
           if pos and neg else None)
    return {'n': len(y), 'useful': sum(y), 'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn,
            'accuracy': (tp + tn) / len(y) if y else None, 'precision': prec, 'recall': rec,
            'f1': f1, 'auc': auc, 'kept_fraction': sum(pred) / len(y) if y else None}


def train(root, labels_path, budgets=(25, 50, 100), out_dir=None):
    root = Path(root)
    out_dir = Path(out_dir or root / 'filter')
    rows = load_labels(labels_path)
    train_rows = [r for r in rows if r['set'] == 'train']
    test_rows = [r for r in rows if r['set'] == 'test']
    if {r['question_id'] for r in train_rows} & {r['question_id'] for r in test_rows}:
        raise ValueError('Train and test pairs share questions')
    idf = build_idf(p for r in read_jsonl(root / 'retrieval' / 'development.jsonl') for p in r['passages'])
    x_test, y_test = matrix(root, test_rows, idf)
    summary = {'labels_sha256': digest(rows), 'features': FEATURES,
               'keep_all_baseline': metrics(y_test, [1.0] * len(y_test)), 'budgets': {}}
    for budget in budgets:
        subset = budget_subset(train_rows, budget)
        x, y = matrix(root, subset, idf)
        model = fit(x, y)
        model.update(budget=budget, idf=idf, training_pairs=[[r['question_id'], r['passage_id']] for r in subset])
        model['model_id'] = digest({k: v for k, v in model.items() if k != 'idf'})
        write_json(out_dir / f'model-{budget}.json', model)
        summary['budgets'][str(budget)] = {
            'model': str(out_dir / f'model-{budget}.json'), 'train': metrics(y, predict(model, x)),
            'test': metrics(y_test, predict(model, x_test)),
            'weights': dict(zip(FEATURES, [round(w, 3) for w in model['weights']]))}
    write_json(out_dir / 'summary.json', summary)
    return summary


def filter_passages(model, question, passages):
    probs = predict(model, features(question, passages, model['idf']))
    return [p for p, v in zip(passages, probs) if v >= model['threshold']], probs
