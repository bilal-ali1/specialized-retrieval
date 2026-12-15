"""Propose evaluation cohorts from frozen questions and evidence metadata, never predictions."""
import argparse
import collections
import csv
import html
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from medqa_eval.common import file_hash, read_jsonl, write_json
from medqa_eval.evidence import CURATED, validate_review
from medqa_eval.retrieval import Retriever

VISUAL = re.compile(r'\b(?:is|are)\s+(?:shown|pictured|illustrated|displayed|depicted)\b|'
                    r'\b(?:indicated|marked)\s+by\s+(?:the|an?)\s+arrow\b|'
                    r'\bshown\s+in\s+(?:the|an?)\s+(?:picture|exhibit|image)\b', re.I)
CONTEXT = re.compile(r'\brefer to the summary above\b', re.I)
KEY_CONCERNS = {
    'medqa-us-test-00290': 'Prior handoff flags p-value interpretation; retain unresolved key concern, do not relabel gold.',
    'medqa-us-test-00736': 'Prior handoff flags potentially multiple defensible options; independent adjudication not performed.',
    'medqa-us-test-01131': 'Prior handoff flags ambiguous aphasia localization; independent clinical adjudication not performed.',
}


def screen(question):
    """Missing-asset policy concerns the benchmark input, not whether a model could guess."""
    reasons, notes = [], []
    if VISUAL.search(question['question']):
        reasons.append('unavailable_visual_or_recording')
        notes.append('Stem explicitly references a displayed asset/arrow; the frozen text-only input does not supply it. Exclude consistently even if other clues might suffice.')
    if CONTEXT.search(question['question']):
        reasons.append('missing_referenced_context')
        notes.append('Stem requests a preceding summary absent from the supplied input; exclude conservatively without judging inferability.')
    if question['id'] in KEY_CONCERNS:
        reasons.append('unresolved_prior_key_concern')
        notes.append(KEY_CONCERNS[question['id']])
    return reasons, notes


def audit(data):
    data = Path(data)
    questions = read_jsonl(data / 'splits/evaluation.jsonl')
    with (data / 'reviews/evaluation.csv').open(newline='') as f:
        reviews = list(csv.DictReader(f))
    lookup = {(r['question_id'], r['condition']): r for r in reviews}
    expected = {(q['id'], c) for q in questions for c in CURATED}
    if len(lookup) != len(reviews) or set(lookup) != expected:
        raise ValueError('Evaluation reviews must cover every question and condition exactly once')
    split_sets = {s: {q['id'] for q in read_jsonl(data / 'splits' / (s + '.jsonl'))}
                  for s in ('pilot', 'development', 'evaluation')}
    if any(split_sets[a] & split_sets[b] for a, b in [('pilot', 'development'), ('pilot', 'evaluation'), ('development', 'evaluation')]):
        raise ValueError('Split question IDs overlap')
    stem_sets = {s: {q['stem_hash'] for q in read_jsonl(data / 'splits' / (s + '.jsonl'))}
                 for s in split_sets}
    if any(stem_sets[a] & stem_sets[b] for a, b in [('pilot', 'development'), ('pilot', 'evaluation'), ('development', 'evaluation')]):
        raise ValueError('Split stem hashes overlap')
    retriever = Retriever(data / 'bm25.sqlite')
    records = []
    try:
        for index, q in enumerate(questions, 1):
            rows = [lookup[q['id'], c] for c in CURATED]
            for row in rows:
                if (row['question'] != q['question'] or json.loads(row['options']) != q['options'] or row['gold_answer'] != q['answer']):
                    raise ValueError('Review source question/key differs from frozen split: ' + q['id'])
                if row['status'] == 'approved':
                    validate_review(row, retriever)
            approved = sum(r['status'] == 'approved' for r in rows)
            reasons, notes = screen(q)
            complete, eligible = approved == 3, not reasons
            exclusions = reasons + ([] if complete else ['incomplete_curated_bundles'])
            pending = {r['condition']: r['rationale'] for r in rows if r['status'] != 'approved'}
            records.append({
                'source_order': index, 'question_id': q['id'],
                **{c + '_status': lookup[q['id'], c]['status'] for c in CURATED},
                'approved_bundle_count': approved, 'previous_complete_case_148': 'yes' if complete else 'no',
                'screening_reason_codes': ';'.join(reasons), 'screening_notes': ' '.join(notes),
                'proposed_primary_include': 'yes' if complete and eligible else 'no',
                'proposed_broader_include': 'yes' if eligible else 'no',
                'primary_exclusion_reason_codes': ';'.join(exclusions),
                'pending_bundle_reasons': json.dumps(pending, ensure_ascii=False),
                'approval_provenance': 'Imported AI-selected bundles; clinical review not independently certified',
                'review_status': 'pending', 'reviewer': '', 'adjudication': '',
            })
    finally:
        retriever.close()
    summary = {
        'status': 'proposed_not_frozen', 'model_predictions_used': False,
        'source_sha256': {str(p.relative_to(data)): file_hash(p) for p in
                          [data / 'splits/evaluation.jsonl', data / 'reviews/evaluation.csv', data / 'bm25.sqlite']},
        'sampled_questions': len(questions), 'review_bundles': len(reviews),
        'bundle_status_counts': dict(collections.Counter(r['status'] for r in reviews)),
        'previous_complete_questions': sum(r['previous_complete_case_148'] == 'yes' for r in records),
        'questions_by_approved_bundle_count': dict(sorted(collections.Counter(r['approved_bundle_count'] for r in records).items())),
        'screening_reason_counts': dict(collections.Counter(c for r in records for c in r['screening_reason_codes'].split(';') if c)),
        'proposed_primary_questions': sum(r['proposed_primary_include'] == 'yes' for r in records),
        'proposed_broader_questions': sum(r['proposed_broader_include'] == 'yes' for r in records),
        'newly_screened_out_complete_cases': [r['question_id'] for r in records if r['previous_complete_case_148'] == 'yes' and r['screening_reason_codes']],
        'screen_eligible_but_curated_incomplete': sum(r['proposed_broader_include'] == 'yes' and r['proposed_primary_include'] == 'no' for r in records),
        'split_ids_and_exact_stem_hashes_disjoint': True,
        'clinical_key_audit': 'Only the three pre-existing handoff concerns are quarantined; no new comprehensive clinical key validation claimed.',
        'selection_bias': 'Complete-case curated cohort is selected for evidence availability and is not an unbiased replacement for the original random sample.',
        'replacement_sampling': 'none proposed; original questions, keys and splits unchanged',
        'human_review': 'All 200 cohort decisions await review; imported approved is not a new clinical sign-off.',
    }
    return questions, records, summary


def make_html(questions, records, path):
    esc = html.escape
    blocks = ['<!doctype html><meta charset="utf-8"><title>Proposed evaluation cohort review</title>',
              '<style>body{max-width:1050px;margin:36px auto;padding:0 20px;font:17px/1.5 Georgia,serif;color:#243440}article{border-top:1px solid #bbc6ce;margin-top:25px;padding-top:16px}pre{white-space:pre-wrap;font:inherit}input{font:inherit;padding:8px;width:75%}summary{cursor:pointer} .flag{color:#89430d}</style>',
              '<h1>Proposed evaluation cohort review</h1><p><strong>Draft only; no evaluation inference performed.</strong> Review the proposed CSV before freezing. Imported bundle approvals are AI-selection metadata, not independently certified clinical review.</p>',
              '<p>Proposed primary cohort: 142 questions. Broader text-only cohort: 185. Original sample: 200. No replacement questions or gold-key edits proposed. Begin with excluded complete cases, then unresolved key/context flags.</p>',
              '<p>Search ID, term or reason: <input id="search" type="search"></p>']
    for q, row in zip(questions, records):
        blocks.extend([f'<article><h2>{row["source_order"]}. {esc(q["id"])}</h2>',
                       f'<p>Primary include: <strong>{row["proposed_primary_include"]}</strong>; broader include: <strong>{row["proposed_broader_include"]}</strong>; approved bundles: {row["approved_bundle_count"]}/3.</p>',
                       '<p class="flag">'+esc(row['primary_exclusion_reason_codes'] or 'No automatic exclusion; human review pending')+'</p>',
                       '<p>'+esc(row['screening_notes'])+'</p>',
                       '<details><summary>Read question and imported pending reasons</summary><pre>'+esc(q['question'])+'</pre>',
                       '<ol type="A">'+''.join('<li>'+esc(q['options'][k])+'</li>' for k in sorted(q['options']))+'</ol>',
                       '<p>Dataset key (unchanged): '+esc(q['answer'])+'</p>',
                       '<pre>'+esc(row['pending_bundle_reasons'])+'</pre></details></article>'])
    blocks.append('<script>document.querySelector("#search").oninput=e=>document.querySelectorAll("article").forEach(a=>a.hidden=!a.textContent.toLowerCase().includes(e.target.value.toLowerCase()));</script>')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(blocks))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=Path('data'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--local-html', type=Path)
    args = parser.parse_args()
    if args.output.exists() or (args.local_html and args.local_html.exists()):
        raise ValueError('Choose new output paths to preserve reviewer decisions')
    questions, records, summary = audit(args.data_dir)
    args.output.mkdir(parents=True)
    with (args.output / 'cohort-review.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0])); writer.writeheader(); writer.writerows(records)
    write_json(args.output / 'summary.json', summary)
    for name, field in [('primary-proposed-ids.json', 'proposed_primary_include'), ('broader-proposed-ids.json', 'proposed_broader_include')]:
        write_json(args.output / name, {'status': 'proposed_not_frozen', 'question_ids': [r['question_id'] for r in records if r[field] == 'yes']})
    if args.local_html:
        make_html(questions, records, args.local_html)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
