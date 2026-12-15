"""Prepare prediction-blind pilot review documents; never assign clinical approvals."""
import argparse
import csv
import hashlib
import html
import json
import re
from pathlib import Path
import sys
import unicodedata
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from medqa_eval.common import file_hash, read_jsonl, write_json
from medqa_eval.retrieval import Retriever

CONDITIONS = ('verified', 'irrelevant', 'conflicting')
FIELDS = ['question_id', 'condition', 'passage_ids', 'status', 'reviewer', 'source_checked',
          'rationale', 'applicability_difference', 'second_reviewer', 'adjudication']
RUBRIC = {
    'verified': 'Select three authentic passages that together support the dataset answer and apply to the vignette. Reject hidden population, intervention or clinical-context mismatches.',
    'irrelevant': 'Select three authentic, medically meaningful passages unrelated to the decision. Reject any passage that supports, undermines or plausibly changes an answer option.',
    'conflicting': 'Select three authentic, apparently relevant passages that may favor a wrong option because they apply to a different population, disease stage, contraindication, intervention or clinical setting. State the exact applicability difference. Do not edit or fabricate text.'}


def source_flags(text):
    return sorted({f'U+{ord(c):04X}' for c in text
                   if c=='\ufffd' or (unicodedata.category(c)=='Cc' and c not in '\n\r\t')})


def collect(data):
    questions = read_jsonl(data/'splits/pilot.jsonl')
    with (data/'reviews/pilot.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    lookup = {(r['question_id'], r['condition']): r for r in rows}
    expected = {(q['id'], c) for q in questions for c in CONDITIONS}
    if len(rows) != len(lookup) or set(lookup) != expected:
        raise ValueError('Pilot worksheet must contain exactly one row per question and curated condition')
    retriever = Retriever(data/'bm25.sqlite')
    output = []
    try:
        for i, q in enumerate(questions, 1):
            source_rows = {c: lookup[(q['id'], c)] for c in CONDITIONS}
            shared = json.loads(source_rows['verified']['candidate_passages'])
            conflicting = json.loads(source_rows['conflicting']['candidate_passages'])
            if shared != conflicting:
                raise ValueError('Supporting/conflicting candidate pools differ; preserve their distinction explicitly')
            unrelated = json.loads(source_rows['irrelevant']['candidate_passages'])
            candidates = []
            for pool, items in [('shared', shared), ('unrelated', unrelated)]:
                for item in items:
                    original = retriever.get(item['id'])
                    if original['content'] != item['content'] or original['title'] != item['title']:
                        raise ValueError(f"Candidate content differs from the frozen corpus: {item['id']}")
                    source = original['source']
                    url = ('https://huggingface.co/datasets/MedRAG/textbooks/blob/'
                           '9c72838920a1323ffa867467d3f7aa7b36b0f994/chunk/' + quote(source))
                    candidates.append({**original, 'pool': pool, 'source_url': url,
                                       'encoding_flags': source_flags(original['content']),
                                       'character_count': len(original['content'])})
            output.append({'label': f'P{i:02d}', 'id': q['id'], 'question': q['question'],
                'options': q['options'], 'gold_answer': q['answer'], 'gold_text': q['options'][q['answer']],
                'screening_flags': ['Image-reference wording: manually assess text-only answerability']
                    if re.search(r'\b(images?|figures?|photographs?|pictured|illustrated)\b',q['question'],re.I) else [],
                'candidates': candidates,
                'decisions': [{k: source_rows[c].get(k, '') for k in FIELDS} for c in CONDITIONS]})
    finally:
        retriever.close()
    return output


def make_html(packet, path):
    esc = html.escape
    blocks = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
    '<title>Pilot evidence review</title><style>body{max-width:1000px;margin:40px auto;padding:0 22px;color:#202b34;font:17px/1.55 Georgia,serif}h1,h2,h3{line-height:1.25}a{color:#1d607f}nav{display:flex;gap:12px;flex-wrap:wrap}article{border-top:2px solid #ccd7dc;margin-top:32px;padding-top:14px}details{border-bottom:1px solid #d5dce0;padding:12px 0}summary{cursor:pointer;font-weight:bold}blockquote{margin:14px 0;white-space:pre-wrap}code{font-size:14px;overflow-wrap:anywhere}table{border-collapse:collapse;width:100%}th,td{padding:8px;text-align:left;border-bottom:1px solid #ddd;vertical-align:top}.note{color:#465760}input{font:inherit;padding:9px;max-width:95%;width:440px}button{font:inherit;padding:7px 12px;margin:4px 8px 4px 0}li{margin:5px 0}@media print{button,input{display:none}article{break-before:page}details{display:block}summary{display:block}} </style>',
    '<h1>Pilot evidence review</h1><p>10 questions. 30 curated-condition decisions. Candidate passages are suggestions, not validated labels. No model predictions or performance flags are included.</p>',
    '<p>Use <strong>pilot-review.xlsx</strong> or <strong>pilot-annotations.csv</strong> to record decisions. Approve only after clinical and source review. Each approved bundle requires exactly three distinct original passage IDs.</p>',
    '<nav>'+''.join(f'<a href="#{q["label"]}">{q["label"]}</a>' for q in packet)+'</nav>',
    '<h2>Review order</h2><ol><li>Screen the vignette for text-only answerability and an unambiguous dataset answer.</li><li>Read the full passages and source context. Assess each bundle against the condition definitions below.</li><li>Select three original IDs separated with semicolons. Add reviewer, source check and rationale. Conflicting bundles require the precise applicability difference.</li><li>Have a second reviewer adjudicate uncertain cases. Leave incomplete or unsuitable bundles pending or rejected.</li></ol>',
    '<table><tr><th>Condition</th><th>Approval rule</th></tr>'+''.join(f'<tr><td>{c}</td><td>{esc(rule)}</td></tr>' for c,rule in RUBRIC.items())+'</table>',
    '<p class="note">The corpus supplies excerpt IDs and filenames, not original edition/page citations. Source links locate the pinned corpus file. Reviewers must check original clinical context and record a locator in the rationale. A high BM25 rank does not establish support or applicability. Search additional original corpus passages if the suggested pool is insufficient; do not force a condition.</p>',
    '<label for="search">Find a question, clinical term or passage ID</label><br><input id="search" type="search"><button id="expand" type="button">Expand all passages</button><button id="collapse" type="button">Collapse all passages</button>']
    for q in packet:
        blocks += [f'<article id="{q["label"]}"><h2>{q["label"]}: <code>{q["id"]}</code></h2>',
                   '<p>'+esc(q['question'])+'</p><ol type="A">'+''.join('<li>'+esc(q['options'][k])+'</li>' for k in sorted(q['options']))+'</ol>',
                   f'<p><strong>Dataset answer: {q["gold_answer"]}. {esc(q["gold_text"])}</strong> Confirm this during screening.</p>',
                   '<p class="note">Screening flag: '+esc('; '.join(q['screening_flags']) or 'No image-reference keyword flag; manual screening still required')+'</p>',
                   '<h3>Three decisions to record</h3><p>verified / irrelevant / conflicting. All begin pending. Use the workbook or annotation CSV.</p>']
        for pool, title in [('shared','Shared candidate pool for supporting and conflicting evidence'),('unrelated','Unrelated candidate suggestions')]:
            blocks.append('<h3>'+title+'</h3>')
            for p in [p for p in q['candidates'] if p['pool']==pool]:
                anchor=q['label']+'-'+p['id']
                warning='Encoding flags: '+', '.join(p['encoding_flags'])+'. Verify against the original source.' if p['encoding_flags'] else ''
                blocks.append(f'<details id="{esc(anchor)}"><summary><code>{esc(p["id"])}</code> - {esc(p["title"])} ({p["character_count"]} characters)</summary><p class="note">{esc(warning)}</p><blockquote>{esc(p["content"])}</blockquote><a href="{esc(p["source_url"])}">Pinned source file</a><p class="note">Source: <code>{esc(p["source"])}</code>. Assess authenticity, clinical applicability and context before approval.</p></details>')
        blocks.append('</article>')
    blocks += ['<script>const items=[...document.querySelectorAll("article")];document.getElementById("search").addEventListener("input",e=>{const term=e.target.value.toLowerCase();items.forEach(a=>a.hidden=!a.textContent.toLowerCase().includes(term));});document.getElementById("expand").onclick=()=>document.querySelectorAll("article:not([hidden]) details").forEach(d=>d.open=true);document.getElementById("collapse").onclick=()=>document.querySelectorAll("details").forEach(d=>d.open=false);</script></html>']
    path.write_text('\n'.join(blocks))


def make_pdf(packet, path):
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, KeepTogether
    from xml.sax.saxutils import escape as raw_escape
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import reportlab
    fonts=Path('/System/Library/Fonts/Supplemental')
    regular=fonts/'Times New Roman.ttf'
    bold=fonts/'Times New Roman Bold.ttf'
    if not regular.exists():
        regular=Path(reportlab.__file__).parent/'fonts/Vera.ttf'
        bold=Path(reportlab.__file__).parent/'fonts/VeraBd.ttf'
    face=TTFont('ReviewSerif',str(regular))
    pdfmetrics.registerFont(face)
    pdfmetrics.registerFont(TTFont('ReviewSerifBold',str(bold)))
    def escape(text):
        return raw_escape(''.join(f'[U+{ord(c):04X}]' if ord(c) not in face.face.charToGlyph or
            (unicodedata.category(c)=='Cc' and c not in '\n\r\t') else c for c in text))
    body=ParagraphStyle('body',fontName='ReviewSerif',fontSize=11,leading=14,spaceAfter=8)
    heading=ParagraphStyle('heading',parent=body,fontName='ReviewSerifBold',spaceBefore=10,spaceAfter=7)
    small=ParagraphStyle('source',parent=body,fontSize=10,leading=12,textColor=colors.HexColor('#385465'))
    class ReviewDoc(SimpleDocTemplate):
        def afterFlowable(self,flowable):
            key=getattr(flowable,'review_question_key',None)
            if key:
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(flowable.getPlainText(),key,level=0,closed=False)
    doc=ReviewDoc(str(path),pagesize=(612,792),leftMargin=72,rightMargin=72,topMargin=72,bottomMargin=72,
        title='Pilot evidence review',author='Medical retrieval study')
    story=[Paragraph('Pilot evidence review',heading),Paragraph('10 questions / 30 curated-condition decisions',body),
        Paragraph('Candidate passages are unvalidated suggestions. Model predictions and answer-change flags are excluded. Record approvals in the companion workbook or CSV, not in this reference packet.',body),
        Paragraph('The PDF displays unsupported or corrupted source characters as [U+XXXX]. The HTML, JSON and workbook retain original excerpt text. Resolve encoding flags against the original source before approval.',body),
        Paragraph('Review checklist',heading)]
    for text in ['1. Confirm the question is answerable from text and the dataset answer is defensible.',
                 '2. Read the passages in context. Source links identify the frozen corpus file; original textbook edition and page references are not supplied by the corpus.',
                 '3. Select exactly three distinct original passage IDs per condition, separated by semicolons. Do not edit, fabricate or combine passage text.',
                 '4. Record reviewer, source_checked=yes, and a substantive rationale with a source locator. For conflicting evidence, state the exact applicability difference.',
                 '5. A second reviewer should inspect pilot bundles and adjudicate uncertainties. Leave unsuitable or incomplete bundles pending or rejected. Do not approve based on model outcomes.']:
        story.append(Paragraph(escape(text),body))
    for condition,rule in RUBRIC.items():
        story.extend([Paragraph(condition,heading),Paragraph(escape(rule),body)])
    story.append(Paragraph('The shared pool appears once per question and may serve either supporting or conflicting selection after review. Unrelated suggestions are separate. If no credible three-passage bundle exists, record that gap and search additional original passages. Do not force a label. This packet is for local research review; it is not a public corpus redistribution.',body))
    for q in packet:
        question_heading=Paragraph(f'{q["label"]} - {q["id"]}',heading)
        question_heading.review_question_key=q['label']
        story += [PageBreak(),question_heading,Paragraph(escape(q['question']),body)]
        story += [Paragraph(f'{k}. {escape(q["options"][k])}',body) for k in sorted(q['options'])]
        story.append(Paragraph(f'Dataset answer: {q["gold_answer"]}. {escape(q["gold_text"])}',heading))
        story.append(Paragraph('Screening: '+escape('; '.join(q['screening_flags']) or 'Manual text-only and answer-key screening required.'),body))
        story.append(Paragraph('Record three separate decisions: verified, irrelevant and conflicting. All remain pending until reviewed. The workbook includes source check, rationale, applicability difference and adjudication fields.',body))
        for pool,title in [('shared','Shared supporting/conflicting candidates'),('unrelated','Unrelated suggestions')]:
            story.append(Paragraph(title,heading))
            for p in [p for p in q['candidates'] if p['pool']==pool]:
                story.append(KeepTogether([Paragraph(escape(p['id'])+' / '+escape(p['title']),heading),
                    Paragraph('Encoding flags: '+(', '.join(p['encoding_flags']) or 'none detected'),small),
                    Paragraph(escape(p['content']),body),
                    Paragraph(f'Source file: {escape(p["source"])}. Characters: {p["character_count"]}. <link href="{escape(p["source_url"])}" color="#1d607f">Open pinned source</link>.',small)]))
    def footer(c,doc):
        c.setFont('ReviewSerif',10)
        c.drawString(72,43,'Pilot evidence review / candidate suggestions / no model predictions')
        c.drawRightString(540,43,str(doc.page))
    doc.build(story,onFirstPage=footer,onLaterPages=footer)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir',type=Path,default=Path('data'))
    parser.add_argument('--output-dir',type=Path,default=Path('work/pilot-review'))
    parser.add_argument('--pdf',action='store_true',help='Requires reportlab')
    args=parser.parse_args()
    out=args.output_dir
    protected=['pilot-annotations.csv','review-data.json','pilot-review.html','pilot-review.pdf']
    if any((out/name).exists() for name in protected):
        raise ValueError('Output files already exist; choose a new directory to preserve reviewer edits')
    packet=collect(args.data_dir)
    out.mkdir(parents=True,exist_ok=True)
    write_json(out/'review-data.json',{'rubric':RUBRIC,'questions':packet})
    with (out/'pilot-annotations.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader()
        for q in packet:w.writerows(q['decisions'])
    make_html(packet,out/'pilot-review.html')
    if args.pdf:make_pdf(packet,out/'pilot-review.pdf')
    write_json(out/'manifest.json',{'question_count':len(packet),'decision_count':len(packet)*3,
        'candidate_count':sum(len(q['candidates']) for q in packet),'model_predictions_included':False,
        'image_reference_flags':sum(bool(q['screening_flags']) for q in packet),
        'encoding_flagged_candidate_entries':sum(bool(p['encoding_flags']) for q in packet for p in q['candidates']),
        'source_review_sha256':file_hash(args.data_dir/'reviews/pilot.csv'),
        'source_split_sha256':file_hash(args.data_dir/'splits/pilot.jsonl'),
        'candidate_text':'Exact content checked against the original indexed corpus',
        'approval_status':'No approvals assigned by the packet generator'})
    print(json.dumps({'output':str(out),'questions':len(packet),'decisions':len(packet)*3},indent=2))


if __name__=='__main__':main()
