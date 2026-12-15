import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

from extensions import cerebras


class CerebrasTest(unittest.TestCase):
    def test_payload_preserves_benchmark_contract_and_uses_provider_fields(self):
        q = {'question': 'Synthetic benchmark question', 'options': {'A': 'one', 'B': 'two'}}
        p = cerebras.request_payload(q, [])
        self.assertEqual(p['model'], 'gpt-oss-120b')
        self.assertEqual(p['reasoning_effort'], 'low')
        self.assertEqual(p['reasoning_format'], 'hidden')
        self.assertEqual(p['max_completion_tokens'], 4096)
        self.assertTrue(p['response_format']['json_schema']['strict'])
        self.assertNotIn('include_reasoning', p)
        with self.assertRaises(ValueError): cerebras.request_payload(q, [], reasoning='none')

    def test_answer_parser_rejects_wrong_schema_and_truncation(self):
        def raw(text, finish='stop'):
            return {'choices': [{'finish_reason': finish, 'message': {'content': text}}]}
        self.assertEqual(cerebras.extract(raw('{"answer":"A"}'), ['A', 'B'])['answer'], 'A')
        self.assertEqual(cerebras.extract(raw('{"answer":"Z"}'), ['A', 'B'])['status'], 'invalid_format')
        self.assertEqual(cerebras.extract(raw('{"answer":"A"}', 'length'), ['A', 'B'])['status'], 'incomplete')

    def test_key_loader_is_literal_and_does_not_override_existing_key(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            p = Path(tmp) / '.env'; p.write_text('CEREBRAS_API_KEY="literal-test-key"\nGROQ_API_KEY=ignored\n')
            cerebras.load_key(p)
            self.assertEqual(cerebras.credential(), 'literal-test-key')
            self.assertNotIn('GROQ_API_KEY', os.environ)
            p.write_text('CEREBRAS_API_KEY=replacement\n'); cerebras.load_key(p)
            self.assertEqual(cerebras.credential(), 'literal-test-key')

    def test_daily_limit_stops_without_retries_and_does_not_echo_body(self):
        error = urllib.error.HTTPError(cerebras.ENDPOINT, 429, 'too many', {},
            io.BytesIO(json.dumps({'error': {'message': 'requests per day; secret-must-not-appear'}}).encode()))
        with patch.dict(os.environ, {'CEREBRAS_API_KEY': 'synthetic-key'}), patch.object(cerebras.urllib.request, 'urlopen', side_effect=error) as call, patch.object(cerebras.time, 'sleep') as sleep:
            with self.assertRaises(RuntimeError) as result:
                cerebras.post({'model': cerebras.MODEL})
            self.assertNotIn('secret-must-not-appear', str(result.exception))
            self.assertEqual(call.call_count, 1)
            sleep.assert_not_called()


if __name__ == '__main__': unittest.main()
