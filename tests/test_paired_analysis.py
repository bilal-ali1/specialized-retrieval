import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('comparison', Path(__file__).resolve().parents[1] / 'scripts/compare_models.py')
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)


class PairedAnalysisTest(unittest.TestCase):
    def test_exact_mcnemar_small_known_discordance(self):
        self.assertEqual(module.exact_mcnemar([(True, True), (False, False)])['p_two_sided_exact'], 1)
        self.assertEqual(module.exact_mcnemar([(True, False)] * 3)['p_two_sided_exact'], .25)
        self.assertEqual(module.exact_mcnemar([(True, False)] + [(False, True)] * 7)['p_two_sided_exact'], .0703125)
        self.assertEqual(module.exact_mcnemar([(True, False)] * 10)['p_two_sided_exact'], .001953125)

    def test_holm_preserves_test_identity_and_monotonic_adjustment(self):
        tests = [{'id': 'a', 'p_two_sided_exact': .01}, {'id': 'b', 'p_two_sided_exact': .04}, {'id': 'c', 'p_two_sided_exact': .03}]
        result = module.holm(tests)
        self.assertEqual([r['id'] for r in result], ['a', 'b', 'c'])
        self.assertEqual([r['p_holm'] for r in result], [.03, .06, .06])
        self.assertEqual([r['reject_at_0_05'] for r in result], [True, False, False])
        self.assertNotIn('p_holm', tests[0])

    def test_paired_missingness_and_membership_are_explicit(self):
        left = {('q1', 'baseline'): ({}, {'status': 'ok', 'correct': True}), ('q2', 'baseline'): ({}, {'status': 'ok', 'correct': False})}
        right = {('q1', 'standard_rag'): ({}, {'status': 'incomplete', 'correct': None}), ('q2', 'standard_rag'): ({}, {'status': 'ok', 'correct': True})}
        pairs, planned = module.matched_pairs(left, right, 'baseline', 'standard_rag')
        self.assertEqual(planned, 2); self.assertEqual(pairs, [(False, True)])
        right.pop(('q1', 'standard_rag'))
        with self.assertRaisesRegex(ValueError, 'question sets'):
            module.matched_pairs(left, right, 'baseline', 'standard_rag')

    def test_harm_contrast_conditions_on_the_original_baseline(self):
        index = {}
        for qid, base, irrelevant, conflicting in [('q1', True, False, True), ('q2', False, False, True), ('q3', True, True, False)]:
            for condition, correct in [('baseline', base), ('irrelevant', irrelevant), ('conflicting', conflicting)]:
                index[qid, condition] = ({}, {'status': 'ok', 'correct': correct})
        result = module.harm_contrast(index, 'irrelevant', 'conflicting')
        self.assertEqual(result['valid_initially_correct_questions'], 2)
        self.assertEqual(result['reference_harm_events'], 1)
        self.assertEqual(result['comparison_harm_events'], 1)
        self.assertEqual(result['harm_rate_difference_comparison_minus_reference'], 0)


if __name__ == '__main__': unittest.main()
