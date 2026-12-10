"""Explicit opt-in, fixed-host JSON transports. No provider fallback or credential persistence."""
import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
FREE_MODEL = "qwen/qwen3-coder:free"
RETRYABLE = {429, 500, 502, 503, 504}
MAX_RESPONSE_BYTES = 2_000_000

class ModelTransportError(ValueError):
    """Provider errors with no response body, prompt, or credentials."""

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def _retry_delay(headers):
    value = headers.get('Retry-After') if headers else None
    if value is None:
        return 1
    try:
        n = float(value)
    except ValueError:
        return None  # Do not retry early when the server specifies an HTTP-date.
    return n if 0 <= n <= 3 else None

def groq_complete(model, messages, schema, max_tokens=1200):
    return _remote_complete('Groq', GROQ_URL, 'GROQ_API_KEY', model, messages, schema, max_tokens)

def openrouter_free_complete(model, messages, schema, max_tokens=1200):
    if model != FREE_MODEL:
        raise ModelTransportError('OpenRouter Free only supports the pinned free model.')
    upstream = os.getenv('OPENROUTER_PROVIDER', '').strip()
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_./-]{0,90}',upstream):
        raise ModelTransportError('Set OPENROUTER_PROVIDER to one allowed free upstream provider slug; automatic routing is disabled.')
    routing=dict(only=[upstream],allow_fallbacks=False,require_parameters=True,
                 max_price=dict(prompt=0,completion=0,request=0))
    return _remote_complete('OpenRouter Free',OPENROUTER_URL,'OPENROUTER_API_KEY',model,messages,schema,max_tokens,routing)

def _remote_complete(label,url,key_variable,model,messages,schema,max_tokens,routing=None):
    """Fixed host and provider; JSON-object mode plus caller-side validation.
    Availability, quota and free-plan enrollment are not inferred from a key.
    """
    if os.getenv('FOUNDERLAB_ALLOW_REMOTE') != '1':
        raise ModelTransportError('Hosted inference is off. Use a local model or explicitly enable the chosen provider.')
    key = os.getenv(key_variable, '').strip()
    if not key:
        raise ModelTransportError(key_variable+' is not configured on the server.')
    if not model or len(model) > 140:
        raise ModelTransportError('Configure a valid model ID on the server.')
    instructions = [m['content'] for m in messages if m['role']=='system']
    instructions.append('Return one JSON object matching this schema. No markdown. '+json.dumps(schema,ensure_ascii=False))
    payload_messages=[dict(role='system',content='\n'.join(instructions))]+[m for m in messages if m['role']!='system']
    payload=dict(model=model,messages=payload_messages,temperature=0,response_format={'type':'json_object'})
    payload['max_tokens' if routing else 'max_completion_tokens']=min(int(max_tokens),3000)
    if label=='Groq' and model in ('openai/gpt-oss-20b','openai/gpt-oss-120b'):
        payload['reasoning_effort']='low'
    if routing: payload['provider']=routing
    data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    opener = build_opener(_NoRedirect())
    for attempt in range(2):
        req = Request(url, data=data, headers={'Content-Type': 'application/json',
                      'Authorization': 'Bearer ' + key, 'Accept': 'application/json'}, method='POST')
        try:
            with opener.open(req, timeout=30) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ModelTransportError(f'{label} response exceeded the configured size limit.')
            obj = json.loads(raw)
            if not isinstance(obj, dict):
                raise ModelTransportError(f'{label} response was not an object.')
            obj['_transport'] = {'provider': label, 'attempts': attempt + 1, 'retries': attempt}
            return obj
        except HTTPError as exc:
            code, delay = exc.code, _retry_delay(exc.headers)
            exc.close()
            if attempt == 0 and code in RETRYABLE and delay is not None:
                time.sleep(delay)
                continue
            if code == 429:
                raise ModelTransportError(f'{label} rate or quota limit reached. Wait for your quota; no other provider was called.') from None
            if code in (401, 403):
                raise ModelTransportError(f'{label} denied access. Verify the server credentials and model permission.') from None
            raise ModelTransportError(f'{label} request failed (HTTP {code}). No other provider was called.') from None
        except (URLError, TimeoutError, OSError):
            if attempt == 0:
                time.sleep(1)
                continue
            raise ModelTransportError(f'Could not reach the configured {label} endpoint. No other provider was called.') from None
        except (json.JSONDecodeError, UnicodeError):
            raise ModelTransportError(f'{label} returned an unreadable response.') from None
