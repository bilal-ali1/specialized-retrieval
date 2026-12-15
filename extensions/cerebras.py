"""Cerebras transport for a future provider-versioned run; frozen v1 code is unchanged."""
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

from medqa_eval.providers import SYSTEM, prompt, schema, extract as extract_chat

MODEL = 'gpt-oss-120b'
ENDPOINT = 'https://api.cerebras.ai/v1/chat/completions'


def load_key(path='.env'):
    if os.environ.get('CEREBRAS_API_KEY'):
        return
    path = Path(path)
    if path.exists():
        for line in path.read_text().splitlines():
            key, sep, value = line.strip().partition('=')
            if sep and key.strip() == 'CEREBRAS_API_KEY':
                value = value.strip().strip('\"\'')
                if value:
                    os.environ.setdefault('CEREBRAS_API_KEY', value)


def credential():
    key = os.environ.get('CEREBRAS_API_KEY')
    if not key:
        raise ValueError('Missing CEREBRAS_API_KEY')
    return key


def request_payload(question, passages, reasoning='low', max_output_tokens=4096):
    if reasoning not in ('low', 'medium', 'high'):
        raise ValueError('GPT-OSS reasoning must be low, medium or high')
    if not isinstance(max_output_tokens, int) or max_output_tokens <= 0:
        raise ValueError('Output token limit must be positive')
    return {'model': MODEL,
            'messages': [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': prompt(question, passages)}],
            'temperature': 1.0, 'stream': False, 'reasoning_effort': reasoning,
            'reasoning_format': 'hidden', 'max_completion_tokens': max_output_tokens,
            'response_format': {'type': 'json_schema', 'json_schema': {
                'name': 'medical_answer', 'strict': True, 'schema': schema(question['options'])}}}


def post(payload, timeout=180, retries=3):
    if payload.get('model') != MODEL:
        raise ValueError('This adapter is restricted to gpt-oss-120b')
    req = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode(), method='POST',
        headers={'Authorization': 'Bearer ' + credential(), 'Content-Type': 'application/json',
                 'User-Agent': 'medqa-retrieval-study/0.1'})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            status, headers = exc.code, exc.headers
            daily_or_credit = False
            try:
                error = json.loads(exc.read()).get('error', {})
                text = str(error.get('message', '')).lower()
                code = str(error.get('code', '')).lower()
                daily_or_credit = any(s in text + ' ' + code for s in (
                    'requests per day', 'tokens per day', 'daily quota', 'insufficient_quota',
                    'credit_balance_exhausted', 'insufficient credit'))
            except (ValueError, TypeError, AttributeError):
                pass
            finally:
                exc.close()
            if daily_or_credit or status not in (408, 429, 500, 502, 503, 504) or attempt == retries:
                suffix = ' (daily quota or credit limit)' if daily_or_credit else ''
                raise RuntimeError(f'cerebras HTTP {status}{suffix}') from None
            try:
                delay = float(headers.get('Retry-After', 0))
            except (ValueError, AttributeError):
                delay = 0
            if delay > 60:
                raise RuntimeError(f'cerebras HTTP {status}; retry after {delay:g} seconds') from None
            time.sleep(max(delay, 2 ** attempt))
        except (urllib.error.URLError, TimeoutError):
            if attempt == retries:
                raise RuntimeError('cerebras network error or timeout') from None
            time.sleep(min(30, 2 ** attempt))


def extract(raw, options):
    # Cerebras and Groq share the documented chat-completion response structure.
    # The experiment's task/response provider must still be recorded as cerebras.
    return extract_chat('groq', raw, options)
