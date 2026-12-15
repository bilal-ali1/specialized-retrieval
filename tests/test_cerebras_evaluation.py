import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('cerebras_run', Path(__file__).resolve().parents[1] / 'scripts/cerebras_evaluation.py')
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)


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


if __name__ == '__main__': unittest.main()
