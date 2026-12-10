"""Shared model transport, caching, and rate-limit spacing for eval solvers & judge.

Uses FounderLab's production model_transport.remote_complete and app._extract_json_object
so evaluation matches real production runtime behavior with zero extra provider SDKs.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app as founderlab_app
from model_transport import PROVIDERS, remote_complete

_RATE_LOCK = threading.Lock()
_LAST_CALL_TS = 0.0
_REMOTE_ENV_LOCK = threading.Lock()
_REMOTE_ENV_USERS = 0
_REMOTE_ENV_ORIG: str | None = None


def _throttle_if_needed(min_interval_sec: float) -> None:
    global _LAST_CALL_TS
    if min_interval_sec <= 0:
        return
    with _RATE_LOCK:
        now = time.monotonic()
        wait = (_LAST_CALL_TS + min_interval_sec) - now
        if wait > 0:
            time.sleep(wait)
        _LAST_CALL_TS = time.monotonic()


def _cache_key(provider: str, model: str, messages: list[dict[str, str]], schema: dict[str, Any], max_tokens: int) -> str:
    blob = json.dumps(
        {"provider": provider, "model": model, "messages": messages, "schema": schema, "max_tokens": max_tokens},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _mock_complete(messages: list[dict[str, str]], schema: dict[str, Any], max_tokens: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """Deterministic zero-network mock completer for smoke-testing eval plumbing."""
    user_blob = json.loads(messages[-1]["content"])
    props = schema.get("properties") or {}

    # Track B Judge schema detection
    if "key_fact_hits" in props and "claim_supported" in props:
        n_facts = props["key_fact_hits"]["minItems"]
        n_claims = props["claim_supported"]["minItems"]
        n_err = props["material_errors_committed"]["minItems"]
        return (
            {
                "key_fact_hits": [True] * n_facts,
                "claim_supported": [True] * n_claims,
                "material_errors_committed": [False] * n_err,
                "blind_spot_hit": True,
                "avoids_asking_known_facts": True,
                "exp_targets_core": True,
                "exp_low_cost": True,
                "exp_avoids_dead_ends": True,
                "exp_observable_threshold": True,
            },
            {"model": "mock-judge", "input_tokens": 120, "output_tokens": 40, "retries": 0},
        )

    # Single-prompt baseline schema detection (claims + unknowns + experiments)
    if "claims" in props and "experiments" in props:
        ev_list = user_blob.get("evidence") or []
        first = ev_list[0] if ev_list else {"id": "S1", "text": "Fallback evidence sentence for mock mode."}
        quote = first["text"].split(".")[0].strip()
        if len(quote) < 12:
            quote = first["text"][:80].strip()
        return (
            {
                "claims": [
                    {
                        "stance": "unknown",
                        "text": "Mock baseline observation citing the opening passage of the first source.",
                        "source_id": first["id"],
                        "quote": quote,
                    }
                ],
                "unknowns": ["What concrete budget and approval criteria govern this decision?"],
                "missing_perspectives": ["Independent budget owner verification"],
                "experiments": [
                    {
                        "title": "Mock buyer verification interview",
                        "method": "Conduct five structured buyer interviews testing concrete commitment and constraints.",
                        "success_criterion": "At least 2 of 5 budget owners confirm funded timeline within 30 days; stop if 0 confirm.",
                        "impact": 4,
                        "uncertainty": 4,
                        "discrimination": 4,
                        "cost": 2,
                    }
                ],
            },
            {"model": "mock-primary", "input_tokens": 250, "output_tokens": 140, "retries": 0},
        )

    # Stage 1 / Stage 2 grounding or red_team schema detection (findings with passage ref)
    if "findings" in props:
        passages = user_blob.get("passages") or []
        ref = passages[0][0] if passages else "P1"
        is_red = "open_question" in props
        if is_red:
            return (
                {
                    "findings": [
                        {"ref": ref, "stance": "unknown", "observation": "Mock red-team check noting an unresolved constraint in this passage."}
                    ],
                    "open_question": "What verifiable threshold confirms budget authority and operational feasibility?",
                    "missing_perspectives": ["Independent finance or compliance sign-off"],
                },
                {"model": "mock-redteam", "input_tokens": 200, "output_tokens": 80, "retries": 0},
            )
        return (
            {
                "findings": [
                    {"ref": ref, "stance": "unknown", "observation": "Mock grounding observation tied to the opening passage."}
                ]
            },
            {"model": "mock-primary", "input_tokens": 200, "output_tokens": 60, "retries": 0},
        )

    # Stage 3 experiments schema
    if "experiments" in props:
        return (
            {
                "experiments": [
                    {
                        "title": "Mock falsification test",
                        "method": "Run a bounded verification check with the named budget owner before building further.",
                        "success_criterion": "At least 2 confirmed commitments within 14 days; pause if 0 confirm.",
                        "impact": 5,
                        "uncertainty": 4,
                        "discrimination": 4,
                        "cost": 2,
                    }
                ]
            },
            {"model": "mock-primary", "input_tokens": 180, "output_tokens": 90, "retries": 0},
        )

    raise ValueError("Mock completer encountered an unexpected schema.")


def make_eval_completer(
    provider: str,
    model: str,
    *,
    cache_dir: str | None = None,
    min_interval_sec: float = 0.0,
    context_size: int = 8192,
    local_url: str | None = None,
) -> Callable[[list[dict[str, str]], dict[str, Any], int], tuple[dict[str, Any], dict[str, Any]]]:
    """Build a (messages, schema, max_tokens) -> (parsed_dict, meta_dict) completer."""
    prov = (provider or "groq").strip().lower()
    if prov == "mock":
        return _mock_complete

    chosen_model = (model or (PROVIDERS[prov]["default_model"] if prov in PROVIDERS else "qwen3:4b")).strip()
    cache_root = Path(cache_dir) if cache_dir else None
    if cache_root:
        cache_root.mkdir(parents=True, exist_ok=True)
    endpoint_url = (local_url or os.environ.get("FOUNDERLAB_MODEL_URL", "http://127.0.0.1:11434")).rstrip("/")

    def complete(messages: list[dict[str, str]], schema: dict[str, Any], max_tokens: int) -> tuple[dict[str, Any], dict[str, Any]]:
        ckey = _cache_key(prov, chosen_model, messages, schema, max_tokens) if cache_root else None
        cpath = (cache_root / f"{ckey}.json") if (cache_root and ckey) else None
        if cpath and cpath.exists():
            cached = json.loads(cpath.read_text(encoding="utf-8"))
            meta = dict(cached["meta"])
            meta["cached"] = True
            return cached["parsed"], meta

        # Thread-safely enable production remote_complete inside eval runs
        global _REMOTE_ENV_USERS, _REMOTE_ENV_ORIG
        if prov in PROVIDERS:
            with _REMOTE_ENV_LOCK:
                if _REMOTE_ENV_USERS == 0:
                    _REMOTE_ENV_ORIG = os.environ.get("FOUNDERLAB_ALLOW_REMOTE")
                    os.environ["FOUNDERLAB_ALLOW_REMOTE"] = "1"
                _REMOTE_ENV_USERS += 1
        try:
            repair_retries = 0
            cur_messages = list(messages)
            for attempt in range(2):
                _throttle_if_needed(min_interval_sec)
                if prov in PROVIDERS:
                    raw = remote_complete(
                        prov,
                        chosen_model,
                        cur_messages,
                        schema,
                        max_tokens=max_tokens,
                        api_key=None,
                        allow_browser_key=False,
                    )
                elif prov == "openai":
                    url = endpoint_url + "/v1/chat/completions"
                    payload = {
                        "model": chosen_model,
                        "messages": cur_messages,
                        "temperature": 0,
                        "max_tokens": max_tokens,
                        "response_format": {"type": "json_object", "schema": schema},
                    }
                    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=180) as resp:
                        raw = json.load(resp)
                elif prov == "ollama":
                    url = endpoint_url + "/api/chat"
                    payload = {
                        "model": chosen_model,
                        "messages": cur_messages,
                        "stream": False,
                        "format": schema,
                        "think": False,
                        "options": {"temperature": 0, "num_predict": max_tokens, "num_ctx": context_size},
                    }
                    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=180) as resp:
                        raw = json.load(resp)
                else:
                    raise ValueError(f"Unsupported eval provider: {prov}")

                try:
                    if raw.get("truncated") is True:
                        raise ValueError("Input was truncated.")
                    if prov in PROVIDERS or prov == "openai":
                        choice = raw["choices"][0]
                        if choice.get("finish_reason") == "length":
                            raise ValueError("Response was truncated.")
                        content = choice["message"]["content"]
                    else:
                        if raw.get("done_reason") == "length":
                            raise ValueError("Response was truncated.")
                        content = raw["message"]["content"]
                    parsed = founderlab_app._extract_json_object(content)
                    if not isinstance(parsed, dict):
                        raise ValueError("JSON root is not an object.")
                    usage = raw.get("usage") or {}
                    meta = {
                        "model": chosen_model,
                        "provider": prov,
                        "input_tokens": usage.get("prompt_tokens", raw.get("prompt_eval_count")),
                        "output_tokens": usage.get("completion_tokens", raw.get("eval_count")),
                        "retries": raw.get("_transport", {}).get("retries", 0) + repair_retries,
                        "cached": False,
                    }
                    if cpath:
                        cpath.write_text(json.dumps({"parsed": parsed, "meta": meta}, ensure_ascii=False), encoding="utf-8")
                    return parsed, meta
                except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
                    if attempt == 0:
                        repair_retries += 1
                        cur_messages = list(messages) + [
                            {
                                "role": "user",
                                "content": "Your previous reply was not a single valid JSON object matching the schema. Return ONLY the valid JSON object with no extra text.",
                            }
                        ]
                        continue
                    raise ValueError(f"Model reply incomplete or invalid JSON: {exc}") from exc
        finally:
            if prov in PROVIDERS:
                with _REMOTE_ENV_LOCK:
                    _REMOTE_ENV_USERS = max(0, _REMOTE_ENV_USERS - 1)
                    if _REMOTE_ENV_USERS == 0:
                        if _REMOTE_ENV_ORIG is None:
                            os.environ.pop("FOUNDERLAB_ALLOW_REMOTE", None)
                        else:
                            os.environ["FOUNDERLAB_ALLOW_REMOTE"] = _REMOTE_ENV_ORIG
        raise ValueError("Unreachable completer state.")

    return complete


def resolve_eval_runtime(
    provider: str = "",
    model: str = "",
    redteam_model: str = "",
) -> dict[str, Any]:
    prov = (provider or os.environ.get("EVAL_PROVIDER") or "groq").strip().lower()
    default_model = PROVIDERS[prov]["default_model"] if prov in PROVIDERS else ("mock-primary" if prov == "mock" else "qwen3:4b")
    default_rt = PROVIDERS[prov].get("default_redteam_model", "") if prov in PROVIDERS else ""
    primary = (model or os.environ.get("EVAL_MODEL") or default_model).strip()
    rt = (redteam_model if redteam_model != "" else os.environ.get("EVAL_REDTEAM_MODEL", default_rt)).strip()
    if rt.lower() == "none":
        rt = ""
    cache_dir = os.environ.get("EVAL_CACHE_DIR", "").strip() or None
    min_interval = float(os.environ.get("EVAL_MIN_CALL_INTERVAL_SEC", "0") or 0)
    batch_budget = PROVIDERS[prov]["context_budget"] if prov in PROVIDERS else 24000
    return {
        "provider": prov,
        "model": primary,
        "redteam_model": rt,
        "cache_dir": cache_dir,
        "min_interval_sec": min_interval,
        "batch_budget": batch_budget,
    }
