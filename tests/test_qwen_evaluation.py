import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from extensions import qwen, frozen_execution

spec = importlib.util.spec_from_file_location('qwen_run', Path(__file__).resolve().parents[1] / 'scripts/qwen_evaluation.py')
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)


class QwenEvaluationTest(unittest.TestCase):
    def original(self, qid='synthetic'):
        return {'task_id': qid, 'question_id': qid, 'provider': 'cerebras', 'model': 'gpt-oss-120b',
                'condition': 'baseline', 'options': ['A', 'B'], 'gold_answer': 'B', 'passage_ids': [],
                'evidence_hash': 'original', 'payload': {'model': 'gpt-oss-120b', 'messages': [{'role': 'user', 'content': qid}],
                'temperature': 1, 'max_completion_tokens': 4096, 'reasoning_effort': 'low', 'reasoning_format': 'hidden'}}

    def test_conversion_changes_only_model_and_reasoning_transport(self):
        old = self.original(); before = copy.deepcopy(old); new = module.convert_task(old)
        self.assertEqual(old, before)
        self.assertEqual(new['model'], 'qwen-3.8-27b')
        self.assertEqual(new['payload']['reasoning_format'], 'parsed')
        self.assertEqual(new['payload']['messages'], old['payload']['messages'])
        self.assertEqual(new['evidence_hash'], old['evidence_hash'])
        self.assertNotEqual(new['task_id'], old['task_id'])

    def test_reasoning_is_not_scored_as_final_answer(self):
        raw = {'model': qwen.MODEL, 'choices': [{'finish_reason': 'stop', 'message': {
            'content': '{"answer":"B"}', 'reasoning': 'Synthetic rationale containing the other letter A'}}]}
        self.assertEqual(qwen.extract(raw, ['A', 'B'])['answer'], 'B')
        payload = qwen.request_payload({'question': 'Synthetic', 'options': {'A': 'one', 'B': 'two'}}, [])
        self.assertEqual(payload['reasoning_format'], 'parsed')
        self.assertEqual(payload['reasoning_effort'], 'low')

    def test_executor_enforces_frozen_pacing_and_does_not_resample(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); freeze = root / 'freeze'; output = root / 'run'; freeze.mkdir(); output.mkdir()
            (freeze / 'freeze.json').write_text('{}')
            plan = {'plan_id': 'synthetic-plan', 'tasks': [module.convert_task(self.original('q1')), module.convert_task(self.original('q2'))]}
            record = {'plan_sha256': 'synthetic', 'operational_pacing': {'minimum_start_interval_seconds': 2.0}}
            raw = {'model': qwen.MODEL, 'choices': [{'finish_reason': 'stop', 'message': {'content': '{"answer":"B"}'}}]}
            verify = lambda *args: (record, plan, 'synthetic-commit')
            with patch.object(qwen, 'load_key'), patch.object(qwen, 'credential', return_value='synthetic'), patch.object(qwen, 'post', return_value=raw) as post, patch.object(frozen_execution.time, 'sleep') as sleep:
                result = frozen_execution.execute(freeze, output, live=True, verify_fn=verify, adapter=qwen)
                self.assertEqual(result['progress']['valid'], 2)
                self.assertEqual(sleep.call_count, 1)
                self.assertGreater(sleep.call_args.args[0], 1.9)
                frozen_execution.execute(freeze, output, live=True, verify_fn=verify, adapter=qwen)
                self.assertEqual(post.call_count, 2)
                self.assertFalse((output / '.run.lock').exists())


if __name__ == '__main__': unittest.main()
