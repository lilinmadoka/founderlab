"""Optional explicit free-tier cloud transports. No credential persistence or silent fallback."""
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
PROVIDERS = {
    "groq": {
        "label": "Groq (Free Tier)",
        "url": GROQ_URL,
        "env_key": "GROQ_API_KEY",
        "default_model": "openai/gpt-oss-120b",
        "default_redteam_model": "openai/gpt-oss-20b",
        "token_field": "max_completion_tokens",
        "json_mode": True,
        "context_budget": 24000,
    },
    "gemini": {
        "label": "Google AI Studio · Gemini (Free Tier)",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "env_key": "GEMINI_API_KEY",
        "default_model": "gemini-3.5-flash-lite",
        "token_field": "max_tokens",
        "json_mode": True,
        "context_budget": 28000,
    },
    "openrouter": {
        "label": "OpenRouter (Free Models Router)",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "env_key": "OPENROUTER_API_KEY",
        "default_model": "openrouter/free",
        "token_field": "max_tokens",
        "json_mode": False,  # Many free routed models reject strict response_format=json_object
        "context_budget": 24000,
    },
    "mistral": {
        "label": "Mistral AI (Free Experiment Plan)",
        "url": "https://api.mistral.ai/v1/chat/completions",
        "env_key": "MISTRAL_API_KEY",
        "default_model": "mistral-small-latest",
        "token_field": "max_tokens",
        "json_mode": True,
        "context_budget": 24000,
    },
}
RETRYABLE = {429, 500, 502, 503, 504}
MAX_RESPONSE_BYTES = 2_000_000


class ModelTransportError(ValueError):
    """Provider errors with no response body, prompt, or credentials."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _retry_delay(headers):
    value = headers.get("Retry-After") if headers else None
    if value is None:
        return 1
    try:
        n = float(value)
    except ValueError:
        return None  # Do not retry early when the server specifies an HTTP-date.
    return n if 0 <= n <= 15 else None


def _merge_schema_into_messages(messages, schema):
    schema_note = (
        "Return ONLY one valid JSON object matching this JSON Schema (no markdown fences, no commentary): "
        + json.dumps(schema, ensure_ascii=False, separators=(",", ":"))
    )
    out = [dict(m) for m in messages]
    if out and out[0].get("role") == "system":
        out[0]["content"] = (out[0].get("content") or "").rstrip() + "\n\n" + schema_note
        return out
    return [{"role": "system", "content": schema_note}, *out]


def remote_complete(provider, model, messages, schema, max_tokens=1600, api_key=None, allow_browser_key=False):
    """Call one allowlisted free-tier OpenAI-compatible provider.

    Holds any provided API key strictly in memory for this single call; never logs
    or persists credentials; never falls back to a different or paid provider.
    """
    spec = PROVIDERS.get(provider)
    if not spec:
        raise ModelTransportError("Unsupported hosted provider.")
    browser_key = (api_key or "").strip() if allow_browser_key else ""
    if not browser_key:
        if os.getenv("FOUNDERLAB_ALLOW_REMOTE") != "1":
            raise ModelTransportError(
                f"Hosted inference ({provider}) is off. Set FOUNDERLAB_ALLOW_REMOTE=1 or supply an ephemeral free API key in the local workbench."
            )
        key = os.getenv(spec["env_key"], "").strip()
        if not key:
            raise ModelTransportError(f"{spec['env_key']} is not configured on the server.")
    else:
        key = browser_key
    model = (model or spec["default_model"]).strip()
    if not model or len(model) > 160:
        raise ModelTransportError(f"Configure a valid {provider} model ID.")
    payload_messages = _merge_schema_into_messages(messages, schema)
    is_oss_reasoning = provider == "groq" and model.startswith("openai/gpt-oss-")
    tok_budget = max(int(max_tokens), 2400) if is_oss_reasoning else int(max_tokens)
    payload = {
        "model": model,
        "messages": payload_messages,
        "temperature": 0,
        spec["token_field"]: min(tok_budget, 4000),
    }
    if is_oss_reasoning:
        payload["reasoning_effort"] = "low"
    if spec["json_mode"]:
        payload["response_format"] = {"type": "json_object"}
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + key,
        "Accept": "application/json",
        "User-Agent": "FounderLab/0.3.1",
    }
    if provider == "openrouter":
        headers["HTTP-Referer"] = "https://github.com/lilinmadoka/founderlab"
        headers["X-Title"] = "FounderLab"
    opener = build_opener(_NoRedirect())
    has_optional_params = ("response_format" in payload) or ("reasoning_effort" in payload)
    for attempt in range(2):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = Request(spec["url"], data=data, headers=headers, method="POST")
        try:
            with opener.open(req, timeout=45) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ModelTransportError(f"{spec['label']} response exceeded the configured size limit.")
            obj = json.loads(raw)
            if not isinstance(obj, dict):
                raise ModelTransportError(f"{spec['label']} response was not a JSON object.")
            obj["_transport"] = {"provider": provider, "attempts": attempt + 1, "retries": attempt}
            return obj
        except HTTPError as exc:
            code, delay = exc.code, _retry_delay(exc.headers)
            exc.close()
            if attempt == 0 and code == 400 and has_optional_params:
                payload.pop("response_format", None)
                payload.pop("reasoning_effort", None)
                has_optional_params = False
                continue
            if attempt == 0 and code in RETRYABLE and delay is not None:
                time.sleep(delay)
                continue
            if code == 429:
                raise ModelTransportError(
                    f"{spec['label']} rate or quota limit reached. Wait briefly and retry; no other provider was called."
                ) from None
            if code in (401, 403):
                raise ModelTransportError(
                    f"{spec['label']} denied access (HTTP {code}). Check your free API key and model ID."
                ) from None
            raise ModelTransportError(
                f"{spec['label']} request failed (HTTP {code}). Check the model ID and retry; no other provider was called."
            ) from None
        except (URLError, TimeoutError, OSError):
            if attempt == 0:
                time.sleep(1)
                continue
            raise ModelTransportError(
                f"Could not reach {spec['label']} endpoint. Check network/proxy connectivity; no other provider was called."
            ) from None
        except (json.JSONDecodeError, UnicodeError):
            raise ModelTransportError(f"{spec['label']} returned an unreadable response.") from None


def groq_complete(model, messages, schema, max_tokens=1200):
    """Backward-compatible wrapper for server-configured Groq calls."""
    return remote_complete("groq", model, messages, schema, max_tokens=max_tokens, api_key=None, allow_browser_key=False)
