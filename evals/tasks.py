"""Inspect AI task definitions for FounderLab evaluation tracks.

Usage examples (run from repo root):
  inspect eval evals/tasks.py@startup_dev --model mockllm/model --max-connections 1 -T solver=baseline -T provider=groq
  inspect eval evals/tasks.py@startup_dev --model mockllm/model --max-connections 1 -T solver=harness  -T provider=groq
  inspect eval evals/tasks.py@contractnli_dev --model mockllm/model --max-connections 1 -T solver=harness -T provider=groq
  inspect eval evals/tasks.py@contradictions_dev --model mockllm/model --max-connections 1 -T solver=harness -T provider=groq
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample

from evals.scorers import contractnli_scorer, contradictions_scorer, startup_scorer
from evals.solvers import founderlab_harness, single_prompt_baseline

DATA_DIR = Path(__file__).resolve().parent / "data"


def _load_jsonl_dataset(filename: str) -> MemoryDataset:
    path = DATA_DIR / filename
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    samples = []
    for r in rows:
        target = r.get("expected_label") or r.get("expected_direction") or ""
        samples.append(
            Sample(
                id=r["id"],
                input=r["hypothesis"],
                target=target,
                metadata={"raw_sample": r, "track": r.get("track"), "split": r.get("split")},
            )
        )
    return MemoryDataset(samples=samples, name=path.stem)


def _pick_solver(solver_name: str, provider: str, model: str, redteam_model: str) -> Any:
    s = (solver_name or "harness").strip().lower()
    if s == "baseline":
        return single_prompt_baseline(provider=provider, model=model)
    if s == "harness":
        return founderlab_harness(provider=provider, model=model, redteam_model=redteam_model)
    raise ValueError(f"Unknown solver '{solver_name}'. Choose 'baseline' or 'harness'.")


@task
def contractnli_dev(solver: str = "harness", provider: str = "", model: str = "", redteam_model: str = "") -> Task:
    return Task(
        dataset=_load_jsonl_dataset("contractnli_dev.jsonl"),
        solver=_pick_solver(solver, provider, model, redteam_model),
        scorer=contractnli_scorer(),
    )


@task
def contractnli_holdout(solver: str = "harness", provider: str = "", model: str = "", redteam_model: str = "") -> Task:
    return Task(
        dataset=_load_jsonl_dataset("contractnli_holdout.jsonl"),
        solver=_pick_solver(solver, provider, model, redteam_model),
        scorer=contractnli_scorer(),
    )


@task
def contradictions_dev(solver: str = "harness", provider: str = "", model: str = "", redteam_model: str = "") -> Task:
    return Task(
        dataset=_load_jsonl_dataset("contradictions_dev.jsonl"),
        solver=_pick_solver(solver, provider, model, redteam_model),
        scorer=contradictions_scorer(),
    )


@task
def contradictions_holdout(solver: str = "harness", provider: str = "", model: str = "", redteam_model: str = "") -> Task:
    return Task(
        dataset=_load_jsonl_dataset("contradictions_holdout.jsonl"),
        solver=_pick_solver(solver, provider, model, redteam_model),
        scorer=contradictions_scorer(),
    )


@task
def startup_dev(
    solver: str = "harness",
    provider: str = "",
    model: str = "",
    redteam_model: str = "",
    deterministic_only: bool = False,
) -> Task:
    return Task(
        dataset=_load_jsonl_dataset("startup_dev.jsonl"),
        solver=_pick_solver(solver, provider, model, redteam_model),
        scorer=startup_scorer(deterministic_only=deterministic_only),
    )


@task
def startup_holdout(
    solver: str = "harness",
    provider: str = "",
    model: str = "",
    redteam_model: str = "",
    deterministic_only: bool = False,
) -> Task:
    return Task(
        dataset=_load_jsonl_dataset("startup_holdout.jsonl"),
        solver=_pick_solver(solver, provider, model, redteam_model),
        scorer=startup_scorer(deterministic_only=deterministic_only),
    )
