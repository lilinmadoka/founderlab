"""Inspect AI scorers and metrics for FounderLab Track A1, Track A2, and Track B.

All mathematical scoring logic lives in evals/scoring_core.py (pure stdlib).
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inspect_ai.scorer import Metric, SampleScore, Score, Target, mean, metric, scorer, stderr
from inspect_ai.solver import TaskState

from evals.runtime import make_eval_completer, resolve_eval_runtime
from evals.scoring_core import (
    build_startup_judge_prompt,
    compute_macro_f1,
    score_contractnli_sample,
    score_contradictions_sample,
    score_startup_sample,
)


def _meta_mean(key: str, default: float = 0.0) -> Metric:
    def _fn(scores: list[SampleScore]) -> float:
        vals = []
        for s in scores:
            md = s.score.metadata or {}
            v = md.get(key)
            if isinstance(v, bool):
                vals.append(1.0 if v else 0.0)
            elif isinstance(v, (int, float)):
                vals.append(float(v))
            else:
                vals.append(default)
        return round(sum(vals) / len(vals), 4) if vals else 0.0

    return _fn


# ---------------- Track A1 Metrics ----------------

@metric
def cnli_macro_f1() -> Metric:
    def _fn(scores: list[SampleScore]) -> float:
        pairs = [
            (str((s.score.metadata or {}).get("expected_label", "")), str((s.score.metadata or {}).get("predicted_label", "")))
            for s in scores
        ]
        return compute_macro_f1(pairs, ("support", "counter", "unknown"))

    return _fn


@metric
def cnli_accuracy() -> Metric:
    return _meta_mean("label_correct")


@metric
def cnli_span_f1() -> Metric:
    return _meta_mean("span_f1")


@metric
def cnli_false_counter_rate() -> Metric:
    def _fn(scores: list[SampleScore]) -> float:
        non_counter = [s for s in scores if (s.score.metadata or {}).get("expected_label") != "counter"]
        if not non_counter:
            return 0.0
        fp = sum(1 for s in non_counter if (s.score.metadata or {}).get("false_counter", 0.0) > 0)
        return round(fp / len(non_counter), 4)

    return _fn


@metric
def grounding_rate() -> Metric:
    return _meta_mean("grounding_ok")


@metric
def avg_elapsed_ms() -> Metric:
    return _meta_mean("elapsed_ms")


@metric
def avg_total_tokens() -> Metric:
    def _fn(scores: list[SampleScore]) -> float:
        vals = [
            float((s.score.metadata or {})["total_tokens"])
            for s in scores
            if isinstance((s.score.metadata or {}).get("total_tokens"), (int, float))
        ]
        return round(sum(vals) / len(vals), 1) if vals else 0.0

    return _fn


@scorer(metrics=[mean(), stderr(), cnli_macro_f1(), cnli_accuracy(), cnli_span_f1(), cnli_false_counter_rate(), grounding_rate(), avg_elapsed_ms(), avg_total_tokens()])
def contractnli_scorer():
    async def score(state: TaskState, target: Target) -> Score:
        sample = state.metadata["raw_sample"]
        output = state.store.get("eval_output")
        meta = state.store.get("eval_meta") or {}
        res = score_contractnli_sample(sample, output, meta)
        res["elapsed_ms"] = meta.get("elapsed_ms")
        res["total_tokens"] = meta.get("total_tokens")
        res["calls"] = meta.get("calls")
        return Score(
            value=res["score"],
            answer=res.get("predicted_label"),
            explanation=json.dumps(res, ensure_ascii=False),
            metadata=res,
        )

    return score


# ---------------- Track A2 Metrics ----------------

@metric
def contra_accuracy() -> Metric:
    return _meta_mean("label_correct")


@metric
def contra_active_citation() -> Metric:
    return _meta_mean("active_citation_ok")


@metric
def contra_dual_source() -> Metric:
    return _meta_mean("dual_source_cited")


@scorer(metrics=[mean(), stderr(), contra_accuracy(), contra_active_citation(), contra_dual_source(), grounding_rate(), avg_elapsed_ms(), avg_total_tokens()])
def contradictions_scorer():
    async def score(state: TaskState, target: Target) -> Score:
        sample = state.metadata["raw_sample"]
        output = state.store.get("eval_output")
        meta = state.store.get("eval_meta") or {}
        res = score_contradictions_sample(sample, output, meta)
        res["elapsed_ms"] = meta.get("elapsed_ms")
        res["total_tokens"] = meta.get("total_tokens")
        res["calls"] = meta.get("calls")
        return Score(
            value=res["score"],
            answer=res.get("predicted_label"),
            explanation=json.dumps(res, ensure_ascii=False),
            metadata=res,
        )

    return score


# ---------------- Track B Metrics ----------------

@metric
def hard_gate_pass_rate() -> Metric:
    return _meta_mean("hard_gates_passed")


@metric
def d1_recall_mean() -> Metric:
    return _meta_mean("d1_recall")


@metric
def d2_precision_mean() -> Metric:
    return _meta_mean("d2_precision")


@metric
def d3_synthesis_mean() -> Metric:
    return _meta_mean("d3_synthesis")


@metric
def d4_experiments_mean() -> Metric:
    return _meta_mean("d4_experiments")


@metric
def d5_frugality_mean() -> Metric:
    return _meta_mean("d5_frugality")


def _run_atomic_judge(sample: dict[str, Any], output: dict[str, Any], runtime_meta: dict[str, Any]) -> tuple[dict[str, Any], str, str]:
    judge_prov = (os.environ.get("EVAL_JUDGE_PROVIDER") or runtime_meta.get("provider") or "groq").strip().lower()
    judge_model = (os.environ.get("EVAL_JUDGE_MODEL") or "").strip()
    if judge_prov == "mock":
        judge_model = "mock-judge"
    elif not judge_model:
        rt = resolve_eval_runtime(provider=judge_prov)
        judge_model = rt["model"]
    cache_dir = os.environ.get("EVAL_CACHE_DIR", "").strip() or None
    min_interval = float(os.environ.get("EVAL_MIN_CALL_INTERVAL_SEC", "0") or 0)
    judge_fn = make_eval_completer(judge_prov, judge_model, cache_dir=cache_dir, min_interval_sec=min_interval)
    messages, schema = build_startup_judge_prompt(sample, output)
    verdict, _ = judge_fn(messages, schema, 1000)
    return verdict, judge_prov, judge_model


@scorer(
    metrics=[
        mean(),
        stderr(),
        hard_gate_pass_rate(),
        d1_recall_mean(),
        d2_precision_mean(),
        d3_synthesis_mean(),
        d4_experiments_mean(),
        d5_frugality_mean(),
        avg_elapsed_ms(),
        avg_total_tokens(),
    ]
)
def startup_scorer(deterministic_only: bool = False):
    det_env = os.environ.get("EVAL_DETERMINISTIC_ONLY", "").strip() == "1"

    async def score(state: TaskState, target: Target) -> Score:
        sample = state.metadata["raw_sample"]
        output = state.store.get("eval_output")
        meta = state.store.get("eval_meta") or {}
        use_det_only = deterministic_only or det_env
        judge_verdict = None
        judge_error = None
        judge_id = None
        if not use_det_only and isinstance(output, dict) and not meta.get("error"):
            try:
                judge_verdict, jp, jm = await asyncio.to_thread(_run_atomic_judge, sample, output, meta)
                judge_id = f"{jp}/{jm}"
            except Exception as exc:
                judge_error = str(exc)
        res = score_startup_sample(sample, output, meta, judge_verdict=judge_verdict)
        res["elapsed_ms"] = meta.get("elapsed_ms")
        res["total_tokens"] = meta.get("total_tokens")
        res["calls"] = meta.get("calls")
        res["retries"] = meta.get("retries")
        if judge_id:
            res["judge_model"] = judge_id
        if judge_error:
            res["judge_error"] = judge_error
        return Score(
            value=res["score"],
            answer=sample.get("expected_direction"),
            explanation=json.dumps(res, ensure_ascii=False),
            metadata=res,
        )

    return score
