import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('cerebras_run', Path(__file__).resolve().parents[1] / 'scripts/cerebras_evaluation.py')
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
report_spec = importlib.util.spec_from_file_location('cerebras_report', Path(__file__).resolve().parents[1] / 'scripts/report_cerebras_evaluation.py')
report_module = importlib.util.module_from_spec(report_spec); report_spec.loader.exec_module(report_module)


class CerebrasEvaluationTest(unittest.TestCase):
    def old_task(self):
        return {'task_id': 'old', 'question_id': 'synthetic', 'provider': 'groq', 'model': 'openai/gpt-oss-120b',
                'condition': 'baseline', 'passage_ids': [], 'evidence_hash': 'original', 'gold_answer': 'B',
                'options': ['A', 'B'], 'payload': {'model': 'openai/gpt-oss-120b',
                'messages': [{'role': 'user', 'content': 'Original input'}], 'include_reasoning': False,
                'temperature': 1.0, 'max_completion_tokens': 4096, 'reasoning_effort': 'low'}}

    def test_conversion_preserves_evidence_input_and_source(self):
        old = self.old_task(); before = copy.deepcopy(old); new = module.convert_task(old)
        self.assertEqual(old, before)
        self.assertEqual(new['evidence_hash'], old['evidence_hash'])
        self.assertEqual(new['payload']['messages'], old['payload']['messages'])
        self.assertEqual(new['provider'], 'cerebras')
        self.assertNotEqual(new['task_id'], old['task_id'])
        self.assertNotIn('include_reasoning', new['payload'])
        self.assertEqual(new['payload']['reasoning_format'], 'hidden')

    def test_saved_api_error_requires_explicit_retry_and_valid_answer_is_never_resampled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); freeze = root / 'freeze'; output = root / 'run'; freeze.mkdir(); output.mkdir()
            (freeze / 'freeze.json').write_text('{}')
            task = module.convert_task(self.old_task())
            plan = {'plan_id': 'test-plan', 'tasks': [task]}
            record = {'plan_sha256': 'test-hash'}
            raw = {'model': 'gpt-oss-120b', 'choices': [{'finish_reason': 'stop', 'message': {'content': '{"answer":"B"}'}}]}
            with patch.object(module, 'verify', return_value=(record, plan, 'test-commit')), patch.object(module.cerebras, 'load_key'), patch.object(module.cerebras, 'credential', return_value='synthetic'), patch.object(module.cerebras, 'post', side_effect=RuntimeError('cerebras HTTP 429')) as post:
                with self.assertRaisesRegex(RuntimeError, 'HTTP 429'):
                    module.execute(freeze, output, live=True)
                self.assertFalse((output / '.run.lock').exists())
                self.assertEqual(json.loads((output / 'progress.json').read_text())['status_counts'], {'api_error': 1})
                module.execute(freeze, output, live=True)
                self.assertEqual(post.call_count, 1)
            with patch.object(module, 'verify', return_value=(record, plan, 'test-commit')), patch.object(module.cerebras, 'load_key'), patch.object(module.cerebras, 'credential', return_value='synthetic'), patch.object(module.cerebras, 'post', return_value=raw) as post:
                result = module.execute(freeze, output, live=True, retry_errors=True)
                self.assertEqual(result['progress']['valid'], 1)
                self.assertEqual(result['progress']['saved_attempts'], 2)
                module.execute(freeze, output, live=True, retry_errors=True)
                self.assertEqual(post.call_count, 1)

    def test_final_report_requires_complete_validated_task_membership(self):
        task = module.convert_task(self.old_task()); plan = {'tasks': [task]}
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            report_module.validate_complete(plan, [])
        raw = {'model': 'gpt-oss-120b', 'choices': [{'finish_reason': 'stop', 'message': {'content': '{"answer":"B"}'}}]}
        row = {k: v for k, v in task.items() if k not in ('payload', 'options')}
        row.update(module.cerebras.extract(raw, task['options']), raw_response=raw, correct=True)
        self.assertEqual(len(report_module.validate_complete(plan, [row])), 1)
        altered = {**row, 'correct': False}
        with self.assertRaisesRegex(ValueError, 'Correctness'):
            report_module.validate_complete(plan, [altered])


if __name__ == '__main__': unittest.main()
