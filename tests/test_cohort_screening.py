import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('cohort_audit', Path(__file__).resolve().parents[1] / 'scripts/audit_evaluation_cohort.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class CohortScreeningTest(unittest.TestCase):
    def reasons(self, text, qid='synthetic'):
        return audit.screen({'id': qid, 'question': text})[0]

    def test_missing_visual_is_excluded_even_with_other_clues(self):
        for text in ['A pedigree chart is shown.', 'A photomicrograph of the biopsy is shown.',
                     'His smear is shown in the picture.', 'Cardiac examination is shown.',
                     'Identify the area indicated by the arrow.', 'The photographs are displayed.']:
            with self.subTest(text=text):
                self.assertEqual(self.reasons(text), ['unavailable_visual_or_recording'])

    def test_clinical_words_and_inline_results_do_not_trigger_visual_exclusion(self):
        for text in ['The patient sees two images on top of each other.',
                     'Her hands exhibit tremors.', 'The examination would most likely have shown weakness.',
                     'The ECG shows sinus tachycardia.', 'Results below: glucose 100, sodium 140.']:
            with self.subTest(text=text):
                self.assertEqual(self.reasons(text), [])

    def test_missing_summary_is_distinct_from_incomplete_curated_evidence(self):
        self.assertEqual(self.reasons('Please refer to the summary above to answer this question.'),
                         ['missing_referenced_context'])

    def test_existing_key_concerns_remain_quarantined_without_relabeling(self):
        for qid in audit.KEY_CONCERNS:
            self.assertEqual(self.reasons('Question without a visual reference.', qid),
                             ['unresolved_prior_key_concern'])


if __name__ == '__main__':
    unittest.main()
