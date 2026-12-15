import copy
import csv
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from medqa_eval.common import write_jsonl
from medqa_eval.evidence import FIELDS
from medqa_eval.retrieval import build

ROOT=Path(__file__).resolve().parents[1]


def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/f'{name}.py')
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value)
    return value


packet=module('prepare_review_packet')
annotations=module('import_review_annotations')


class ReviewMaterialsTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.q={'id':'medqa-us-train-00001','question':'A patient has symptoms. Photographs are shown.',
                'options':{'A':'Choice one','B':'Choice two','C':'Choice three','D':'Choice four'},'answer':'A'}
        write_jsonl(self.root/'splits/pilot.jsonl',[self.q])
        self.passages=[{'id':f'book_{i}','title':'Book','content':f'Original passage {i}.','contents':f'Original passage {i}.'} for i in range(3)]
        write_jsonl(self.root/'raw/corpus/book.jsonl',self.passages);build(self.root)
        self.rows=[{'question_id':self.q['id'],'condition':c,'passage_ids':'','status':'pending','reviewer':'',
            'rationale':'','applicability_difference':'','source_checked':'','question':self.q['question'],
            'options':json.dumps(self.q['options']),'gold_answer':'A','candidate_passages':json.dumps(self.passages)}
            for c in ['verified','irrelevant','conflicting']]
        self.save()

    def save(self):
        p=self.root/'reviews/pilot.csv';p.parent.mkdir(exist_ok=True)
        with p.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(self.rows)

    def tearDown(self):self.tmp.cleanup()

    def test_packet_preserves_original_text_and_pending_status(self):
        data=packet.collect(self.root)
        self.assertEqual(len(data),1)
        self.assertTrue(data[0]['screening_flags'])
        self.assertTrue(all(r['status']=='pending' for r in data[0]['decisions']))
        self.assertEqual(data[0]['candidates'][0]['content'],self.passages[0]['content'])
        self.assertEqual(len(data[0]['candidates']),6)

    def test_changed_candidate_text_is_rejected(self):
        modified=copy.deepcopy(self.passages);modified[0]['content']='Edited medical claim'
        self.rows[0]['candidate_passages']=json.dumps(modified)
        self.rows[2]['candidate_passages']=json.dumps(modified);self.save()
        with self.assertRaisesRegex(ValueError,'differs from the frozen corpus'):packet.collect(self.root)

    def test_selected_review_resolves_outside_pool_and_requires_new_human_review(self):
        for row in self.rows:
            row.update(passage_ids='book_0;book_1;book_2', status='approved', reviewer='Imported name',
                       source_checked='yes', rationale='Imported AI rationale', applicability_difference='Different context',
                       candidate_passages='[]')
        self.save()
        before=(self.root/'reviews/pilot.csv').read_bytes()
        data=packet.collect(self.root, selected_only=True)
        self.assertEqual(len(data[0]['candidates']),9)
        self.assertEqual(data[0]['candidates'][0]['content'],self.passages[0]['content'])
        self.assertTrue(all(r['status']=='pending' and not r['reviewer'] and not r['source_checked'] for r in data[0]['decisions']))
        self.assertTrue(all(r['status']=='approved' and r['reviewer']=='Imported name' for r in data[0]['imported_decisions']))
        self.assertEqual(before,(self.root/'reviews/pilot.csv').read_bytes())
        html_path=self.root/'selected.html';packet.make_html(data,html_path)
        text=html_path.read_text()
        self.assertIn('Imported AI rationale',text)
        self.assertIn('Different context',text)
        self.assertIn('Human review: pending',text)
        self.rows[0]['passage_ids']='book_0;book_0;book_1';self.save()
        with self.assertRaisesRegex(ValueError,'three distinct'):packet.collect(self.root, selected_only=True)

    def test_import_preserves_canonical_question_and_ignores_injected_gold(self):
        rows=copy.deepcopy(self.rows)
        rows[0]['question']='Injected replacement question';rows[0]['gold_answer']='D'
        result=annotations.merge_annotations(self.root,rows)
        self.assertEqual(result[0]['question'],self.q['question'])
        self.assertEqual(result[0]['gold_answer'],'A')
        self.assertTrue(all(r['status']=='pending' for r in result))

    def test_import_requires_exact_row_keys(self):
        with self.assertRaisesRegex(ValueError,'cover every'):annotations.merge_annotations(self.root,self.rows[:-1])
        with self.assertRaisesRegex(ValueError,'Duplicate or unknown'):annotations.merge_annotations(self.root,self.rows+[self.rows[0]])

    def test_approved_metadata_and_original_ids_are_required(self):
        rows=copy.deepcopy(self.rows);rows[0].update(status='approved')
        with self.assertRaises(ValueError):annotations.merge_annotations(self.root,rows)
        rows[0].update(reviewer='Mock reviewer',source_checked='yes',rationale='Test fixture rationale',passage_ids='book_0;book_1;book_2')
        result=annotations.merge_annotations(self.root,rows)
        self.assertEqual(result[0]['status'],'approved')
        rows[0]['passage_ids']='book_0;book_1;invented'
        with self.assertRaisesRegex(ValueError,'Unknown passage'):annotations.merge_annotations(self.root,rows)

    def test_conflict_requires_applicability_and_adjudication_is_preserved(self):
        rows=copy.deepcopy(self.rows)
        rows[2].update(status='approved',reviewer='Mock reviewer',source_checked='yes',
                       rationale='Test rationale',passage_ids='book_0;book_1;book_2')
        with self.assertRaisesRegex(ValueError,'applicability difference'):annotations.merge_annotations(self.root,rows)
        rows[2].update(applicability_difference='Different test population',second_reviewer='Mock second',adjudication='Test decision')
        result=annotations.merge_annotations(self.root,rows)
        self.assertIn('Mock second',result[2]['reviewer'])
        self.assertIn('Adjudication: Test decision',result[2]['rationale'])


if __name__=='__main__':unittest.main()
