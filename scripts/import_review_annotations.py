"""Validate human annotations and export a canonical review CSV; default is no apply."""
import argparse
import csv
import datetime
import json
from pathlib import Path
import posixpath
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from medqa_eval.evidence import FIELDS, validate_review, import_review
from medqa_eval.retrieval import Retriever

N={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
   'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
COLS={'B':'label','C':'condition','D':'passage_ids','E':'status','F':'reviewer',
      'G':'source_checked','H':'rationale','I':'applicability_difference',
      'J':'second_reviewer','K':'adjudication','L':'question_id'}
STATUSES={'pending','approved','rejected','needs_discussion'}


def read_annotations(path):
    path=Path(path)
    if path.suffix.lower()=='.csv':
        with path.open(newline='',encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    if path.suffix.lower()!='.xlsx':raise ValueError('Annotations must be the packet XLSX or CSV')
    with zipfile.ZipFile(path) as z:
        book=ET.fromstring(z.read('xl/workbook.xml'))
        sheet=next((s for s in book.findall('s:sheets/s:sheet',N) if s.attrib['name']=='Decisions'),None)
        if sheet is None:raise ValueError('Workbook has no Decisions sheet')
        rid=sheet.attrib['{'+N['r']+'}id']
        rels=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        target=next(r.attrib['Target'] for r in rels if r.attrib['Id']==rid)
        part=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            shared=[''.join(t.itertext()) for t in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('s:si',N)]
        doc=ET.fromstring(z.read(part))
        result=[]
        for row in doc.findall('s:sheetData/s:row',N):
            if int(row.attrib['r'])<7:continue
            record={}
            for cell in row.findall('s:c',N):
                col=''.join(c for c in cell.attrib['r'] if c.isalpha())
                if col not in COLS:continue
                if cell.find('s:f',N) is not None:raise ValueError('Decision fields must contain literal annotations, not formulas')
                kind=cell.attrib.get('t')
                value=cell.findtext('s:v',default='',namespaces=N)
                if kind=='s':value=shared[int(value)]
                elif kind=='inlineStr':value=''.join(cell.find('s:is',N).itertext())
                record[COLS[col]]=value
            if any(v.strip() for v in record.values()):result.append(record)
        return result


def merge_annotations(data, annotations):
    data=Path(data)
    with (data/'reviews/pilot.csv').open(newline='') as f:original=list(csv.DictReader(f))
    expected={(r['question_id'],r['condition']):r for r in original}
    if len(expected)!=len(original):raise ValueError('Canonical worksheet contains duplicate question/condition keys')
    lookup={}
    for r in annotations:
        key=(r.get('question_id','').strip(),r.get('condition','').strip().lower())
        if key not in expected or key in lookup:raise ValueError(f'Duplicate or unknown annotation key: {key}')
        lookup[key]=r
    if set(lookup)!=set(expected):raise ValueError('Annotation rows do not cover every original question/condition')
    merged=[]
    retriever=Retriever(data/'bm25.sqlite')
    try:
        for key, source in expected.items():
            r=lookup[key]
            target=dict(source)
            for field in ('passage_ids','status','reviewer','source_checked','rationale','applicability_difference'):
                target[field]=str(r.get(field,'')).strip()
            target['status']=target['status'].lower()
            target['source_checked']=target['source_checked'].lower()
            if target['status'] not in STATUSES:raise ValueError(f'Invalid status for {key}')
            second=str(r.get('second_reviewer','')).strip()
            adjudication=str(r.get('adjudication','')).strip()
            if second:target['reviewer']+=('; second reviewer: ' if target['reviewer'] else 'Second reviewer: ')+second
            if adjudication:target['rationale']+=('\nAdjudication: ' if target['rationale'] else 'Adjudication: ')+adjudication
            if target['status']=='approved':validate_review(target,retriever)
            # Original question, choices, key and candidate text always come from canonical data.
            merged.append(target)
    finally:retriever.close()
    return merged


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--annotations',type=Path,required=True)
    p.add_argument('--data-dir',type=Path,default=Path('data'))
    p.add_argument('--output',type=Path)
    p.add_argument('--apply',action='store_true',help='Back up and update the canonical worksheet, then import approved bundles')
    args=p.parse_args()
    rows=merge_annotations(args.data_dir,read_annotations(args.annotations))
    output=args.output or args.data_dir/'reviews/pilot.reviewed.csv'
    if output.exists():raise ValueError('Output already exists; choose another filename to preserve annotations')
    if output.resolve()==(args.data_dir/'reviews/pilot.csv').resolve():raise ValueError('Use --apply rather than overwriting the canonical CSV directly')
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();writer.writerows(rows)
    result={'output':str(output),'rows':len(rows),'approved':sum(r['status']=='approved' for r in rows),'applied':False}
    if args.apply:
        canonical=args.data_dir/'reviews/pilot.csv'
        stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        backup=canonical.with_name('pilot.before-import-'+stamp+'.csv')
        shutil.copy2(canonical,backup)
        shutil.copy2(output,canonical)
        result.update(import_review(args.data_dir,'pilot'),applied=True,backup=str(backup))
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
