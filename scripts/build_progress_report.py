from pathlib import Path
import csv
import json
import sqlite3
from collections import Counter
import sys
from xml.sax.saxutils import escape

from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, Color, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle

BASE = Path(__file__).resolve().parents[1]
PROJECT = BASE
OUT = BASE / 'reports/progress-2026-11-24'
OUT.mkdir(parents=True, exist_ok=True)
(BASE / 'work').mkdir(exist_ok=True)

def read(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

splits = {s: read(PROJECT / 'data/splits' / f'{s}.jsonl') for s in ('evaluation', 'development', 'pilot')}
retrieval = {s: read(PROJECT / 'data/retrieval' / f'{s}.jsonl') for s in splits}
answers = Counter(q['answer'] for q in splits['evaluation'])
retrieved_sources = Counter(p['title'] for row in retrieval['evaluation'] for p in row['passages'])
db = sqlite3.connect(f'file:{PROJECT / "data/bm25.sqlite"}?mode=ro', uri=True)
corpus_sources = dict(db.execute('SELECT title,COUNT(*) FROM passages GROUP BY title'))
db.close()
total_corpus = sum(corpus_sources.values())
total_retrieved = sum(retrieved_sources.values())
approval_counts = {}
for split in splits:
    with (PROJECT / 'data/reviews' / f'{split}.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    approval_counts[split] = {'approved': sum(r['status'] == 'approved' for r in rows), 'total': len(rows)}
hashes = {s: {q['stem_hash'] for q in rows} for s, rows in splits.items()}
overlaps = {f'{a}/{b}': len(hashes[a] & hashes[b]) for i, a in enumerate(hashes) for b in list(hashes)[i+1:]}
unique_passages = len({p['id'] for row in retrieval['evaluation'] for p in row['passages']})
same_source = sum(len({p['title'] for p in row['passages']}) == 1 for row in retrieval['evaluation'])
audit = {
    'snapshot_date': '2026-11-24',
    'split_counts': {s: len(q) for s, q in splits.items()},
    'exact_normalized_stem_overlaps': overlaps,
    'retrieval_top3_coverage': {s: {'complete': sum(len(r['passages']) == 3 for r in rows),
                                  'total': len(rows)} for s, rows in retrieval.items()},
    'evaluation_answer_counts': dict(sorted(answers.items())),
    'corpus_passages': total_corpus, 'corpus_sources': corpus_sources,
    'evaluation_retrieved_passage_slots': total_retrieved,
    'evaluation_retrieved_sources': dict(retrieved_sources),
    'evaluation_unique_retrieved_passages': unique_passages,
    'evaluation_single_textbook_bundles': same_source,
    'evidence_bundle_approvals': approval_counts,
    'live_valid_predictions': 0,
    'note': 'Infrastructure and retrieval diagnostics only; no model-performance or clinical-relevance results.'
}
(OUT / 'progress-audit.json').write_text(json.dumps(audit, indent=2) + '\n')

Q1 = [
    'We have established a reproducible data and evaluation pipeline for studying when medical retrieval changes correct answers into incorrect answers. We downloaded the English four-option MedQA data (10,178 training questions and 1,273 test questions) and selected 200 held-out evaluation questions. We also reserved 490 development questions and a separate 10-question pilot set from training data. The three selected sets have no overlapping normalized exact question stems. Source revisions, file hashes, and the sampling seed are recorded.',
    'We selected the MedRAG textbook corpus and built a BM25 index covering 125,847 passages from 18 textbooks. All 200 evaluation questions, 490 development questions, and 10 pilot questions have three stored retrieval results. Both models will receive identical evidence for each condition. We implemented API adapters for GPT-5.2 and Gemini 3.1 Pro, standardized prompts and answer parsing, resumable response logs, and code for accuracy, retrieval harm, correction rates, and confidence intervals. Fourteen automated offline tests pass, including mocked API responses; these tests do not establish live model performance.',
    'Relative to the roadmap, week 1 setup is largely complete: the data splits, reference corpus, and evidence definitions are documented, although manual question screening and clinical review remain. Week 2 is partially complete: API and retrieval implementation are finished, but baseline-versus-RAG measurements are pending. Week 3 is at the preparation stage: candidate evidence worksheets and approval rules exist, but no curated bundles have been approved and no five-condition pilot has run. We therefore have implementation results and retrieval diagnostics, not evidence supporting or rejecting the research hypotheses.'
]
Q2 = [
    'The immediate blocker is paid API access. Both configured keys could access model metadata, but generation requests returned HTTP 429. OpenAI reported an exhausted credit balance; Gemini reported a zero free-tier quota for Gemini 3.1 Pro. Consequently, the live pilot produced no valid predictions. These failures are logged as API errors rather than incorrect medical answers.',
    'A separate challenge is evidence validity. BM25 retrieves lexical matches but cannot determine whether a passage supports the correct answer, is unrelated, or is clinically inapplicable. The corpus and questions also require checks for outdated guidance, ambiguous answers, image dependence, and near-duplicates. Our automatic screening and exact-stem checks do not fully resolve these issues. These dependencies mean that the original week 2 measurement and week 3 validation milestones cannot yet be reported as complete.'
]
Q3 = [
    'We will retain the original research question, two models, 200-question evaluation set, and five evidence conditions. The main change is to sequence the remaining work around funding and clinical review. Before purchasing credits personally, we propose requesting school-funded API access or reimbursement approval. While funding is pending, we can manually screen the pilot questions and review the 30 pilot evidence bundles: ten questions under each of the three curated conditions.',
    'Once billing is available, we will first run the prepared two-question, eight-response pilot covering both models under baseline and standard RAG. This will validate live response formats, token usage, and cost. We will then pilot all five conditions on the separate pilot set after evidence approval, freeze the protocol, and proceed to the 200-question evaluation. The development set will remain separate for the later low-label filtering extension.',
    'The retrieval audit gives us a concrete review priority. Pharmacology and internal medicine together account for 313 of 600 evaluation retrieval slots (52.2%). Pharmacology contributes 27.5% of retrieved slots despite representing only 5.8% of indexed passages. We will inspect a prespecified pilot sample for clinical applicability and option-driven lexical matches; this concentration alone does not show retrieval failure. We will preserve the frozen evaluation sample and avoid tuning against evaluation outcomes. The evaluation answer keys are also uneven (A=51, B=59, C=53, D=37), so a fixed-letter baseline and the sampling limitation should be reported.',
    'Overall, the implementation foundation is in place, but the experimental schedule is at risk until billing and evidence validation are resolved. Funding confirmation, completion of pilot review, and a successful live pilot are the next decision points. If these dependencies extend into the main experiment window, we will revise the timeline with the instructor rather than describe incomplete experiments as completed milestones.'
]
(OUT/'progress-report-text.txt').write_text(
    'PROJECT PROGRESS REPORT\nBilal Ali and Abhinav Chede\nNovember 24, 2026\n\n' +
    '\n\n'.join(['1. What are the results so far, and were the initial milestones completed?', *Q1,
                 '2. What problems or challenges affected progress?', *Q2,
                 '3. What changes are being made to the research plan?', *Q3]) + '\n')

text = 'PROJECT PROGRESS REPORT\nNovember 24, 2026\n\n'
for title, paras in [('1. Results and milestones', Q1), ('2. Problems and challenges', Q2), ('3. Changes to the research plan', Q3)]:
    text += title + '\n\n' + '\n\n'.join(paras) + '\n\n'
(OUT / 'report-answers.txt').write_text(text)

INK = HexColor('#202a32')
BLUE = HexColor('#24617a')
LIGHT = HexColor('#d9e7ed')
GRAY = HexColor('#d5d9dc')
MUTED = HexColor('#52616c')
ORANGE = HexColor('#a85a20')
GREEN = HexColor('#39735b')
W,H = 612,792
LEFT,RIGHT,TOP,BOTTOM = 72,540,720,72
WIDTH = RIGHT-LEFT
style = ParagraphStyle('body', fontName='Times-Roman', fontSize=11, leading=14.2, textColor=INK, spaceAfter=8)
boldstyle = ParagraphStyle('heading', parent=style, fontName='Times-Bold', spaceAfter=8)
cellstyle = ParagraphStyle('cell', parent=style, leading=12.5, spaceAfter=0)
c = canvas.Canvas(str(OUT / 'project-progress-report.pdf'), pagesize=(W,H))
c.setTitle('Medical Retrieval Study - Progress Report')
c.setAuthor('Bilal Ali and Abhinav Chede')

def para(text, y, bold=False, width=WIDTH, x=LEFT):
    p = Paragraph(text, boldstyle if bold else style)
    _, height = p.wrap(width, 1000)
    if y-height < BOTTOM:
        raise RuntimeError(f'Text exceeds one-inch margin: {text[:70]}')
    p.drawOn(c,x,y-height)
    return y-height-8

def footer(page):
    c.setFont('Times-Roman',11)
    c.setFillColor(MUTED)
    c.drawString(LEFT,43,'Medical retrieval study | Progress as of November 24, 2026')
    c.drawRightString(RIGHT,43,str(page))

# Page 1: direct answers to the first two required questions.
y = para('Project progress report', TOP, True)
y = para('Bilal Ali and Abhinav Chede | November 24, 2026', y)
y = para('1. Results and milestones', y, True)
for p in Q1: y=para(p,y)
y = para('2. Problems and challenges', y, True)
for p in Q2: y=para(p,y)
footer(1)
c.showPage()

# Page 2: revised plan and categorical milestone status, without invented percentages.
y=para('3. Changes to the research plan', TOP, True)
for p in Q3: y=para(p,y)
y=para('Milestone status and next action',y,True)
rows = [
    ['Roadmap item','Observed status','Next action'],
    ['Week 1: data, corpus, definitions','Largely complete','Finish manual screening and clinical sign-off.'],
    ['Week 2: API and BM25 implementation','Implemented; 14 offline tests pass','Validate live response handling.'],
    ['Week 2: baseline/RAG measurements','Blocked by API billing','Enable funded access; run small pilot.'],
    ['Week 3: curated evidence','0/30 pilot bundles approved','Review original passages and applicability.'],
    ['Week 3: five-condition pilot','Pending review and billing','Approve evidence, run pilot, freeze protocol.'],
]
table=Table([[Paragraph(escape(s),cellstyle) for s in row] for row in rows], colWidths=[152,148,168])
table.setStyle(TableStyle([
    ('BACKGROUND',(0,0),(-1,0),LIGHT),('VALIGN',(0,0),(-1,-1),'TOP'),
    ('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),
    ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),
    ('LINEBELOW',(0,0),(-1,0),.6,GRAY),
    ('LINEBELOW',(0,1),(-1,-1),.3,GRAY)]))
_,th=table.wrap(WIDTH,1000)
if y-th<BOTTOM: raise RuntimeError(f'Table exceeds margins: y={y}, h={th}')
table.drawOn(c,LEFT,y-th)
footer(2)
c.showPage()

# Page 3: two measured diagnostics. All chart text is 11-point Times.
c.setFont('Times-Bold',11)
c.setFillColor(INK)
c.drawString(LEFT,TOP,'Measured diagnostics: data balance and retrieval composition')
c.setFont('Times-Roman',11)
c.drawString(LEFT,TOP-20,'These are dataset and retrieval audits, not model-performance results.')

def label(x,y,s,bold=False,color=INK):
    c.setFillColor(color)
    c.setFont('Times-Bold' if bold else 'Times-Roman',11)
    c.drawString(x,y,s)

label(LEFT,664,'A. Evaluation answer-key distribution (n = 200)',True)
x0,x1=110,498
scale=(x1-x0)/70
for i,(letter,count) in enumerate(sorted(answers.items())):
    y=632-i*29
    label(LEFT+7,y+1,letter)
    c.setFillColor(BLUE); c.rect(x0,y-2,count*scale,15,fill=1,stroke=0)
    label(x0+count*scale+7,y,f'{count} ({count/2:.1f}%)')
axis_y=525
c.setStrokeColor(GRAY); c.line(x0,axis_y,x1,axis_y)
for n in [0,20,40,60]:
    x=x0+n*scale
    c.line(x,axis_y,x,axis_y-4)
    label(x-4,axis_y-18,str(n))
label(250,axis_y-35,'Number of questions')
y=para('Action: retain the frozen sample and report answer-position imbalance. A fixed-B predictor would score 29.5%; this is a dataset diagnostic, not an LLM result.',475)

label(LEFT,405,'B. Corpus share versus retrieval share',True)
label(LEFT,387,'Denominators: 125,847 indexed passages; 600 retrieved passage slots.')
label(LEFT+15,365,'Corpus',color=MUTED)
c.setFillColor(GRAY);c.rect(LEFT,365,10,10,fill=1,stroke=0)
label(LEFT+115,365,'Retrieved')
c.setFillColor(BLUE);c.rect(LEFT+100,365,10,10,fill=1,stroke=0)
top = [name for name,_ in retrieved_sources.most_common(5)]
cats=top+['Other textbooks']
names={'Pharmacology_Katzung':'Pharmacology','InternalMed_Harrison':'Internal medicine',
       'Pediatrics_Nelson':'Pediatrics','First_Aid_Step2':'First Aid Step 2',
       'Surgery_Schwartz':'Surgery','Other textbooks':'Other textbooks'}
x0,x1=204,510
scale=(x1-x0)/60
for i,name in enumerate(cats):
    y=335-i*29
    if name=='Other textbooks':
        cp=sum(v for k,v in corpus_sources.items() if k not in top)/total_corpus*100
        rp=sum(v for k,v in retrieved_sources.items() if k not in top)/total_retrieved*100
    else:
        cp=corpus_sources[name]/total_corpus*100
        rp=retrieved_sources[name]/total_retrieved*100
    label(LEFT,y-3,names[name])
    for pct,dy,color in [(cp,4,GRAY),(rp,-7,BLUE)]:
        c.setFillColor(color);c.rect(x0,y+dy,pct*scale,8,fill=1,stroke=0)
        label(x0+pct*scale+4,y+dy-1,f'{pct:.1f}%')
axis_y=166
c.setStrokeColor(GRAY);c.line(x0,axis_y,x1,axis_y)
for n in [0,15,30,45,60]:
    x=x0+n*scale
    c.line(x,axis_y,x,axis_y-4)
    label(x-4,axis_y-18,str(n))
label(262,axis_y-35,'Share (%)')
y=para('Action: prioritize clinical applicability review of pharmacology-heavy pilot retrievals. Corpus availability and question mix differ; concentration does not demonstrate error or relevance.',116)
footer(3)
c.save()

(OUT/'figure-captions.txt').write_text(
    'Figure A. Gold answer-key distribution in the frozen 200-question evaluation sample. Counts: A=51, B=59, C=53, D=37. The fixed-B accuracy of 29.5% is computed from labels only and is not an LLM result.\n\n'
    'Figure B. Textbook representation in the full index versus the evaluation retrieval outputs. Corpus denominator: 125,847 passages. Retrieval denominator: 600 passage slots (200 questions x top 3); repeated passages count each time. Pharmacology and internal medicine supply 313/600 slots (52.2%). This composition audit does not assess clinical relevance or answer correctness.\n')
print(json.dumps({'pdf': str(OUT/'project-progress-report.pdf'), 'pages': 3,
                  'body_font':'Times-Roman 11 pt','body_margins_inches':1,
                  'audit': str(OUT/'progress-audit.json')},indent=2))

# Additional export: operational readiness with explicit per-task denominators.
chart=canvas.Canvas(str(BASE/'work/readiness.pdf'),pagesize=(612,504))
chart.setFont('Times-Bold',11)
chart.setFillColor(INK)
chart.drawString(72,432,'Operational progress: completed work and remaining gates')
chart.setFont('Times-Roman',11)
chart.drawString(72,410,'Each bar uses its own task denominator; no overall completion score.')
metrics=[('Evaluation retrieval bundles',200,200),('Development retrieval bundles',490,490),
         ('Pilot retrieval bundles',10,10),('Offline checks (includes mocked APIs)',14,14),
         ('Approved pilot evidence bundles',approval_counts['pilot']['approved'],30),
         ('Valid responses in planned live pilot',0,8)]
for i,(name,n,d) in enumerate(metrics):
    y=376-i*43
    chart.setFillColor(INK);chart.setFont('Times-Roman',11)
    chart.drawString(72,y,name)
    chart.drawRightString(540,y,f'{n} / {d}')
    chart.setFillColor(HexColor('#e5e9ec'));chart.rect(72,y-17,468,9,fill=1,stroke=0)
    if n:
        chart.setFillColor(BLUE);chart.rect(72,y-17,468*n/d,9,fill=1,stroke=0)
chart.setFillColor(INK)
chart.drawString(72,93,'Next gates: fund API access, approve pilot evidence, validate live outputs.')
chart.drawString(72,72,'Snapshot: November 24, 2026. Completed retrieval does not prove relevance.')
chart.save()
