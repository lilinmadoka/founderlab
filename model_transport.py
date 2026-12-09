"""Optional explicit Groq transport. No provider fallback or credential persistence."""
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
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
    """OpenAI-compatible JSON mode, with schema checked by the caller.

    This is opt-in, not a fallback for a local provider. The operator must use a
    free-tier project and confirm venue/terms before sending authorized inputs.
    Sends only to the fixed Groq API host; holds the secret in this process.
    """
    if os.getenv('FOUNDERLAB_ALLOW_REMOTE') != '1':
        raise ModelTransportError('Hosted inference is off. Use a local model or explicitly enable Groq on the server.')
    key = os.getenv('GROQ_API_KEY', '').strip()
    if not key:
        raise ModelTransportError('GROQ_API_KEY is not configured on the server.')
    if not model or len(model) > 140:
        raise ModelTransportError('Configure a valid Groq model ID on the server.')
    payload_messages = [
        {'role': 'system', 'content': 'Return one JSON object matching this schema. No markdown. ' + json.dumps(schema, ensure_ascii=False)},
        *messages,
    ]
    data = json.dumps({'model': model, 'messages': payload_messages,
                       'temperature': 0, 'max_completion_tokens': min(int(max_tokens), 3000),
                       'response_format': {'type': 'json_object'}}, ensure_ascii=False).encode('utf-8')
    opener = build_opener(_NoRedirect())
    for attempt in range(2):
        req = Request(GROQ_URL, data=data, headers={'Content-Type': 'application/json',
                      'Authorization': 'Bearer ' + key, 'Accept': 'application/json'}, method='POST')
        try:
            with opener.open(req, timeout=30) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ModelTransportError('Groq response exceeded the configured size limit.')
            obj = json.loads(raw)
            if not isinstance(obj, dict):
                raise ModelTransportError('Groq response was not an object.')
            obj['_transport'] = {'provider': 'groq', 'attempts': attempt + 1, 'retries': attempt}
            return obj
        except HTTPError as exc:
            code, delay = exc.code, _retry_delay(exc.headers)
            exc.close()
            if attempt == 0 and code in RETRYABLE and delay is not None:
                time.sleep(delay)
                continue
            if code == 429:
                raise ModelTransportError('Groq rate or quota limit reached. Wait for your quota; no other provider was called.') from None
            if code in (401, 403):
                raise ModelTransportError('Groq denied access. Verify the server credentials and model permission.') from None
            raise ModelTransportError(f'Groq request failed (HTTP {code}). No other provider was called.') from None
        except (URLError, TimeoutError, OSError):
            if attempt == 0:
                time.sleep(1)
                continue
            raise ModelTransportError('Could not reach the configured Groq endpoint. No other provider was called.') from None
        except (json.JSONDecodeError, UnicodeError):
            raise ModelTransportError('Groq returned an unreadable response.') from None
