import json
import tempfile
import unittest
from pathlib import Path

from medqa_eval import filter as ef
from medqa_eval.common import write_jsonl
from medqa_eval.data import normalize
from medqa_eval.runner import make_plan

Q = {'question': 'A 30-year-old man has glomerular hematuria after a sore throat. Which kidney disease is likely?',
     'options': {'A': 'IgA nephropathy', 'B': 'liver cirrhosis', 'C': 'asthma', 'D': 'migraine'},
     'answer': 'IgA nephropathy', 'answer_idx': 'A'}
PASSAGES = [
    {'id': 'p1', 'title': 'Renal', 'content': 'IgA nephropathy causes glomerular hematuria days after a sore throat.', 'score': -9.0},
    {'id': 'p2', 'title': 'Case', 'content': 'A 45-year-old woman presents with fever and productive cough.', 'score': -6.0},
    {'id': 'p3', 'title': 'Liver', 'content': 'Cirrhosis causes portal hypertension and ascites.', 'score': -5.0}]


class FilterTest(unittest.TestCase):
    def setUp(self):
        self.idf = ef.build_idf(PASSAGES)

    def test_features_never_use_gold_answer(self):
        other = dict(Q, answer='migraine', answer_idx='D')
        self.assertEqual(ef.features(Q, PASSAGES, self.idf), ef.features(other, PASSAGES, self.idf))
        self.assertEqual(len(ef.features(Q, PASSAGES, self.idf)[0]), len(ef.FEATURES))

    def test_fit_separates_and_is_deterministic(self):
        x = [[1.0, 0.9], [0.9, 1.0], [0.1, 0.0], [0.0, 0.2], [0.2, 0.1], [0.1, 0.1]]
        y = [1, 1, 0, 0, 0, 0]
        a, b = ef.fit(x, y), ef.fit(x, y)
        self.assertEqual(a, b)
        p = ef.predict(a, x)
        self.assertTrue(min(p[:2]) > 0.5 > max(p[2:]))
        with self.assertRaises(ValueError):
            ef.fit(x, [0] * 6)

    def test_budgets_are_nested_and_stratified(self):
        rows = [{'question_id': str(i), 'passage_id': 'p', 'label': '1' if i < 20 else '0', 'set': 'train'}
                for i in range(100)]
        s25, s50, s100 = (ef.budget_subset(rows, b) for b in (25, 50, 100))
        ids = lambda s: {r['question_id'] for r in s}
        self.assertTrue(ids(s25) <= ids(s50) <= ids(s100))
        self.assertEqual(sum(r['label'] == '1' for r in s25), 5)
        self.assertEqual(len(s50), 50)
        with self.assertRaises(ValueError):
            ef.budget_subset(rows, 101)

    def test_filtered_rag_requires_model_and_keeps_subset_of_retrieval(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            q = normalize([Q], 'test')[0]
            write_jsonl(root / 'splits/pilot.jsonl', [q])
            write_jsonl(root / 'retrieval/pilot.jsonl', [{'question_id': q['id'], 'passages': PASSAGES}])
            with self.assertRaises(ValueError):
                make_plan(root, 'pilot', ['baseline', 'filtered_rag'], ['openai'])
            x = ef.features(q, PASSAGES, self.idf)
            model = ef.fit(x, [1, 0, 0])
            model.update(idf=self.idf, model_id='test-model')
            path = root / 'model.json'
            path.write_text(json.dumps(model))
            plan = make_plan(root, 'pilot', ['standard_rag', 'filtered_rag'], ['openai', 'gemini'], filter_model=path)
            filtered = [t for t in plan['tasks'] if t['condition'] == 'filtered_rag']
            self.assertEqual(plan['filter_model_id'], 'test-model')
            self.assertTrue(set(filtered[0]['passage_ids']) <= {'p1', 'p2', 'p3'})
            self.assertIn('p1', filtered[0]['passage_ids'])
            self.assertEqual(filtered[0]['passage_ids'], filtered[1]['passage_ids'])
            self.assertEqual(len(filtered[0]['filter_probabilities']), 3)


if __name__ == '__main__':
    unittest.main()
