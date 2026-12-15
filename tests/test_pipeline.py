import json
import io
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from medqa_eval.common import read_jsonl, write_jsonl
from medqa_eval.data import normalize, prepare
from medqa_eval.evidence import validate_review
from medqa_eval.providers import credential, extract, prompt, request_payload, post
from medqa_eval.report import paired_metrics, report
from medqa_eval.retrieval import build, Retriever
from medqa_eval.runner import DEFAULTS, DEFAULT_PROVIDERS, load_env, make_plan, run


def question(i=0, stem=None):
    return {'question': stem or f'Clinical question {i}: which organ?',
            'options': {'A':'kidney', 'B':'liver', 'C':'lung', 'D':'heart'},
            'answer': 'kidney', 'answer_idx': 'A'}


def completed(answer='A'):
    return {'status':'completed', 'model':'gpt-5.2-2025-12-11',
            'output':[{'type':'message', 'content':[{'type':'output_text', 'text':json.dumps({'answer':answer})}]}]}


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.q = normalize([question()], 'test')[0]

    def tearDown(self):
        self.tmp.cleanup()

    def test_split_reproducibility_and_no_leakage(self):
        # Include a duplicate test stem in training and within test.
        train = [question(i+100) for i in range(30)] + [question(0)]
        test = [question(i) for i in range(10)] + [question(0)]
        write_jsonl(self.root/'raw/medqa/phrases_no_exclude_train.jsonl', train)
        write_jsonl(self.root/'raw/medqa/phrases_no_exclude_test.jsonl', test)
        first = prepare(self.root, 7, 5, 10, 2)
        second = prepare(self.root, 7, 5, 10, 2)
        self.assertEqual(first, second)
        splits = [read_jsonl(self.root/'splits'/f'{s}.jsonl') for s in ['evaluation','development','pilot']]
        hashes = [{q['stem_hash'] for q in split} for split in splits]
        for i in range(3):
            for j in range(i):
                self.assertFalse(hashes[i] & hashes[j])
        self.assertEqual([len(s) for s in splits], [5,8,2])

    def test_bad_gold_label_fails(self):
        q = question()
        q['answer_idx'] = 'B'
        with self.assertRaises(ValueError):
            normalize([q], 'train')

    def test_prompt_and_payload_do_not_expose_gold(self):
        q = dict(self.q, answer='SECRET GOLD ANSWER', rationale='SECRET RATIONALE')
        for provider in ['openai','gemini','groq']:
            payload = request_payload(provider, 'test-model', q, [], DEFAULTS)
            serialized = json.dumps(payload)
            self.assertNotIn('SECRET', serialized)
            self.assertIn('kidney', serialized)
        self.assertNotIn('Reference passages', prompt(q, []))

    def test_provider_extraction(self):
        self.assertEqual(extract('openai', completed(), 'ABCD')['answer'], 'A')
        raw = {'modelVersion':'gemini-3.1-pro-preview', 'candidates':[{'finishReason':'STOP',
               'content':{'parts':[{'thought':True,'text':'ignore me'}, {'text':'{"answer":"B"}'}]}}]}
        self.assertEqual(extract('gemini', raw, 'ABCD')['answer'], 'B')

    def test_invalid_and_truncated_answers_are_not_guessed(self):
        raw = completed('Z')
        self.assertEqual(extract('openai', raw, 'ABCD')['status'], 'invalid_format')
        raw = completed()
        raw['status'] = 'incomplete'
        self.assertIsNone(extract('openai', raw, 'ABCD')['answer'])
        self.assertEqual(extract('gemini', {'candidates':[]}, 'ABCD')['status'], 'blocked')
        raw = {'status':'completed','output':[{'content':[{'type':'refusal','refusal':'no'}]}]}
        self.assertEqual(extract('openai', raw, 'ABCD')['status'], 'refusal')

    def test_http_retry_and_redacted_errors(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def read(self): return b'{"status":"completed"}'
        err = urllib.error.HTTPError('https://example.com', 429, 'quota', {}, None)
        with patch.dict(os.environ, {'OPENAI_API_KEY':'test-secret'}), \
             patch('urllib.request.urlopen', side_effect=[err, Response()]) as call, \
             patch('time.sleep'):
            self.assertEqual(post('openai','model',{})['status'], 'completed')
            self.assertEqual(call.call_count, 2)
        err = urllib.error.HTTPError('https://example.com', 401, 'test-secret', {}, None)
        with patch.dict(os.environ, {'OPENAI_API_KEY':'test-secret'}), \
             patch('urllib.request.urlopen', side_effect=err):
            with self.assertRaisesRegex(RuntimeError, '^openai HTTP 401$'):
                post('openai','model',{})

    def test_billing_errors_stop_without_retries(self):
        cases = [('openai', {'code':'credit_balance_exhausted','type':'insufficient_quota'}, 'credit_balance_exhausted'),
                 ('gemini', {'code':429,'status':'RESOURCE_EXHAUSTED',
                             'message':'Free Tier quota limit: 0'}, 'free_tier_zero_quota')]
        for provider, body, expected in cases:
            err = urllib.error.HTTPError('https://example.com',429,'quota',{},
                                          io.BytesIO(json.dumps({'error':body}).encode()))
            with patch.dict(os.environ, {'OPENAI_API_KEY':'test','GEMINI_API_KEY':'test'}), \
                 patch('urllib.request.urlopen', side_effect=err) as call, patch('time.sleep') as sleep:
                with self.assertRaisesRegex(RuntimeError, expected):
                    post(provider,'model',{})
                self.assertEqual(call.call_count,1)
                sleep.assert_not_called()

    def test_bm25_returns_original_passages(self):
        docs = [dict(id=str(i), title='Reference', content=content, contents=content)
                for i, content in enumerate(['kidney renal glomerular disease','liver hepatic bile',
                                             'lung pulmonary alveoli','heart cardiac output'])]
        write_jsonl(self.root/'raw/corpus/book.jsonl', docs)
        self.assertEqual(build(self.root)['passages'], 4)
        r = Retriever(self.root/'bm25.sqlite')
        try:
            q = {'question':'renal glomerular kidney','options':{}}
            a = r.search(q)
            self.assertEqual(a[0]['id'], '0')
            self.assertEqual(a, r.search(q))
            self.assertEqual(r.get('0')['content'], docs[0]['content'])
            with self.assertRaises(ValueError): r.get('missing')
        finally:
            r.close()

    def test_review_requires_approval_and_applicability(self):
        class Lookup:
            def get(self,pid): return {'id':pid}
        row = {'condition':'conflicting','status':'approved','reviewer':'reviewer',
               'rationale':'different patient group','source_checked':'yes',
               'applicability_difference':'','passage_ids':'a;b;c'}
        with self.assertRaises(ValueError): validate_review(row, Lookup())
        row['applicability_difference'] = 'adult evidence for a child'
        self.assertEqual(len(validate_review(row, Lookup())), 3)
        row['status'] = 'pending'
        with self.assertRaises(ValueError): validate_review(row, Lookup())

    def make_plan(self):
        write_jsonl(self.root/'splits/pilot.jsonl', [self.q])
        passages = [{'id':str(i),'title':'source','content':'reference text'} for i in range(3)]
        write_jsonl(self.root/'retrieval/pilot.jsonl', [{'question_id':self.q['id'],'passages':passages}])
        return make_plan(self.root,'pilot',['baseline','standard_rag'],['openai','gemini'])

    def test_both_models_receive_identical_evidence(self):
        plan = self.make_plan()
        for condition in ['baseline','standard_rag']:
            a,b = [t for t in plan['tasks'] if t['condition']==condition]
            self.assertEqual(a['payload']['input'], b['payload']['contents'][0]['parts'][0]['text'])
            self.assertEqual(a['evidence_hash'], b['evidence_hash'])

    def test_unapproved_condition_fails_before_api_calls(self):
        self.make_plan()
        write_jsonl(self.root/'evidence/pilot.jsonl', [])
        with self.assertRaises(ValueError):
            make_plan(self.root,'pilot',['baseline','verified'],['openai'])

    def test_dry_run_and_resume(self):
        plan = self.make_plan()
        out = self.root/'run'
        result = run(plan,out)
        self.assertEqual(result['planned_calls'], 4)
        self.assertFalse((out/'responses.jsonl').exists())
        def mock(provider, model, payload):
            if provider == 'openai': return completed()
            return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"answer":"A"}'}]}}]}
        with patch.dict(os.environ, {'OPENAI_API_KEY':'test','GEMINI_API_KEY':'test'}):
            self.assertEqual(run(plan,out,True,max_calls=2,transport=mock,pause=0)['new_calls'],2)
            self.assertEqual(run(plan,out,True,transport=mock,pause=0)['new_calls'],2)
            self.assertEqual(run(plan,out,True,transport=mock,pause=0)['new_calls'],0)
        self.assertEqual(len(read_jsonl(out/'responses.jsonl')),4)
        result = report(out)
        self.assertTrue(all(g['valid_accuracy']==1 for g in result['accuracy']))
        self.assertTrue(all(g['harm_rate']==0 for g in result['paired_comparisons']))
        changed = dict(plan, plan_id='changed')
        with self.assertRaises(ValueError): run(changed,out)

    def test_paired_harm_and_correction_denominators(self):
        result = paired_metrics([(True,False),(True,True),(False,True),(False,False)])
        self.assertEqual(result['harm_rate'], .5)
        self.assertEqual(result['correction_rate'], .5)
        self.assertEqual(result['accuracy_change'], 0)
        self.assertIsNone(paired_metrics([])['harm_rate'])
        self.assertIsNone(paired_metrics([(True,True)])['correction_rate'])

    def test_empty_report_does_not_fabricate_accuracy(self):
        out = self.root/'run'
        run(self.make_plan(),out)
        result = report(out)
        self.assertTrue(all(g['valid_accuracy'] is None for g in result['accuracy']))

    def test_groq_payload_uses_strict_schema_and_correct_token_field(self):
        payload = request_payload('groq','openai/gpt-oss-120b',self.q,[],DEFAULTS)
        self.assertEqual(payload['max_completion_tokens'],4096)
        self.assertNotIn('max_output_tokens',payload)
        self.assertFalse(payload['include_reasoning'])
        self.assertNotIn('reasoning_format',payload)  # Unsupported by GPT-OSS.
        self.assertEqual(payload['reasoning_effort'],'low')
        output = payload['response_format']['json_schema']
        self.assertTrue(output['strict'])
        self.assertEqual(output['schema']['properties']['answer']['enum'],list('ABCD'))

    def test_groq_extract_handles_usage_and_bad_finish_reasons(self):
        raw={'model':'openai/gpt-oss-120b','usage':{'total_tokens':123},'choices':[
            {'finish_reason':'stop','message':{'content':'{"answer":"C"}','reasoning':'Do not parse this.'}}]}
        result=extract('groq',raw,list('ABCD'))
        self.assertEqual(result['answer'],'C')
        self.assertEqual(result['usage']['total_tokens'],123)
        self.assertEqual(result['returned_model'],'openai/gpt-oss-120b')
        for finish,expected in [('length','incomplete'),('content_filter','blocked'),('tool_calls','invalid_format')]:
            raw['choices'][0]['finish_reason']=finish
            result=extract('groq',raw,list('ABCD'))
            self.assertEqual(result['status'],expected)
            self.assertIsNone(result['answer'])
        raw['choices'][0]['finish_reason']='stop'
        raw['choices'][0]['message']['refusal']='Cannot answer'
        self.assertEqual(extract('groq',raw,list('ABCD'))['status'],'refusal')
        self.assertEqual(extract('groq',{},list('ABCD'))['status'],'invalid_format')

    def test_groq_post_uses_own_endpoint_and_key(self):
        class Response:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self):return b'{"choices":[]}'
        with patch.dict(os.environ,{'GROQ_API_KEY':'groq-test-only','OPENAI_API_KEY':'not-groq'}), \
             patch('urllib.request.urlopen',return_value=Response()) as call:
            post('groq','openai/gpt-oss-120b',{})
            request=call.call_args.args[0]
            self.assertEqual(request.full_url,'https://api.groq.com/openai/v1/chat/completions')
            self.assertEqual(request.get_header('Authorization'),'Bearer groq-test-only')
            self.assertEqual(request.get_header('User-agent'),'medqa-retrieval-study/0.1')

    def test_dotenv_loads_groq_without_overwriting_environment(self):
        path=self.root/'.env'
        path.write_text('GROQ_API_KEY="local-test"\nGEMINI_API_KEY=gemini-test\n')
        with patch.dict(os.environ,{'GROQ_API_KEY':'environment-test'},clear=True):
            load_env(path)
            self.assertEqual(credential('groq'),'environment-test')
            self.assertEqual(credential('gemini'),'gemini-test')
            with self.assertRaisesRegex(ValueError,'Unknown provider'):credential('wrong')

    def test_free_models_have_identical_evidence_and_resume_without_openai_key(self):
        self.make_plan()
        plan=make_plan(self.root,'pilot',['baseline','standard_rag'],list(DEFAULT_PROVIDERS))
        self.assertEqual(plan['models'],{'gemini':'gemini-3.5-flash-lite','groq':'openai/gpt-oss-120b'})
        for condition in ['baseline','standard_rag']:
            a,b=[t for t in plan['tasks'] if t['condition']==condition]
            self.assertEqual(a['evidence_hash'],b['evidence_hash'])
            self.assertEqual(a['payload']['contents'][0]['parts'][0]['text'],b['payload']['messages'][1]['content'])
        def mock(provider,model,payload):
            if provider=='groq':
                return {'model':model,'choices':[{'finish_reason':'stop','message':{'content':'{"answer":"A"}'}}]}
            return {'modelVersion':model,'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"answer":"A"}'}]}}]}
        out=self.root/'free-run'
        with patch.dict(os.environ,{'GEMINI_API_KEY':'test','GROQ_API_KEY':'test'},clear=True), \
             patch('medqa_eval.runner.load_env'):
            self.assertEqual(run(plan,out,True,max_calls=1,transport=mock,pause=0)['new_calls'],1)
            self.assertEqual(run(plan,out,True,transport=mock,pause=0)['new_calls'],3)
            self.assertEqual(run(plan,out,True,transport=mock,pause=0)['new_calls'],0)
        summary=report(out)
        self.assertEqual(summary['models'],plan['models'])
        self.assertTrue(all(g['valid_accuracy']==1 for g in summary['accuracy']))
        self.assertIn('openai/gpt-oss-120b',(out/'report.md').read_text())

    def test_missing_groq_fails_before_any_provider_request(self):
        self.make_plan()
        plan=make_plan(self.root,'pilot',['baseline','standard_rag'],list(DEFAULT_PROVIDERS))
        with patch.dict(os.environ,{'GEMINI_API_KEY':'test'},clear=True), \
             patch('medqa_eval.runner.load_env'), patch('medqa_eval.providers.post') as transport:
            with self.assertRaisesRegex(ValueError,'GROQ_API_KEY'):
                run(plan,self.root/'missing-key',live=True,pause=0)
            transport.assert_not_called()

    def test_groq_long_retry_after_and_daily_quota_stop(self):
        cases=[({'Retry-After':'120'},{'code':'rate_limit_exceeded'},'retry after 120'),
               ({},{'code':'rate_limit_exceeded','message':'Tokens per day limit reached'},'daily_quota_exhausted')]
        for headers,error,expected in cases:
            err=urllib.error.HTTPError('https://example.com',429,'quota',headers,
                                      io.BytesIO(json.dumps({'error':error}).encode()))
            with patch.dict(os.environ,{'GROQ_API_KEY':'test'}), \
                 patch('urllib.request.urlopen',side_effect=err) as request,patch('time.sleep') as sleep:
                with self.assertRaisesRegex(RuntimeError,expected):post('groq','model',{})
                self.assertEqual(request.call_count,1)
                sleep.assert_not_called()

    def test_cli_defaults_to_free_pair_and_generates_only_a_dry_run(self):
        self.make_plan()
        out=self.root/'cli-run'
        process=subprocess.run([sys.executable,'-m','medqa_eval','--data-dir',str(self.root),
                               'run','--split','pilot','--limit','1','--output',str(out)],
                               capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(process.stdout)['planned_calls'],4)
        plan=json.loads((out/'plan.json').read_text())
        self.assertEqual(plan['providers'],['gemini','groq'])
        self.assertEqual(plan['settings']['groq_reasoning'],'low')
        self.assertFalse((out/'responses.jsonl').exists())


if __name__ == '__main__':
    unittest.main()
