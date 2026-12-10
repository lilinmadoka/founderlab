#!/usr/bin/env python3
"""Summarize Inspect AI .eval (zip) or .json logs into a Markdown ablation table.

Pure Python standard library — works with or without inspect_ai installed.
Usage:
  python3 evals/summarize.py logs/
  python3 evals/summarize.py run1.eval run2.eval
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path
from typing import Any


def read_inspect_log(path: Path) -> dict[str, Any]:
    if path.suffix == ".eval" and zipfile.is_zipfile(path):
        with zipfile.ZipFile(path, "r") as zf:
            header = json.loads(zf.read("header.json").decode("utf-8"))
            return header
    return json.loads(path.read_text(encoding="utf-8"))


def extract_row(path: Path) -> dict[str, Any] | None:
    try:
        data = read_inspect_log(path)
    except Exception:
        return None
    ev = data.get("eval") or {}
    results = data.get("results") or {}
    scores = results.get("scores") or []
    if not ev or not scores:
        return None
    task_name = str(ev.get("task") or path.stem).split("/")[-1]
    task_args = ev.get("task_args") or {}
    solver = str(task_args.get("solver") or "harness")
    provider = str(task_args.get("provider") or "env")
    model = str(task_args.get("model") or ev.get("model") or "")
    metrics_raw = scores[0].get("metrics") or {}
    metrics = {k: (v.get("value") if isinstance(v, dict) else v) for k, v in metrics_raw.items()}
    return {
        "file": path.name,
        "created": str(ev.get("created") or ""),
        "task": task_name,
        "solver": solver,
        "provider": provider,
        "model": model,
        "samples": results.get("completed_samples") or results.get("total_samples") or 0,
        "metrics": metrics,
    }


def collect_logs(targets: list[str]) -> list[dict[str, Any]]:
    files: list[Path] = []
    for t in targets:
        p = Path(t)
        if p.is_dir():
            files.extend(sorted(p.rglob("*.eval")))
            files.extend(sorted(p.rglob("*.json")))
        elif p.is_file():
            files.append(p)
    rows = []
    for f in files:
        if f.name in ("integrity_manifest.json", "logs.json"):
            continue
        row = extract_row(f)
        if row:
            rows.append(row)
    rows.sort(key=lambda r: (r["task"], r["solver"], r["created"]))
    return rows


def format_markdown(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "No Inspect AI evaluation logs found."
    lines = ["# FounderLab Evaluation Summary", ""]
    by_task: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_task.setdefault(r["task"], []).append(r)

    for task_name, group in by_task.items():
        lines.append(f"## Task: `{task_name}`")
        lines.append("")
        # Collect ordered metric keys
        preferred = [
            "mean", "cnli_macro_f1", "cnli_accuracy", "cnli_span_f1", "cnli_false_counter_rate",
            "contra_accuracy", "contra_active_citation", "contra_dual_source",
            "hard_gate_pass_rate", "d1_recall_mean", "d2_precision_mean", "d3_synthesis_mean",
            "d4_experiments_mean", "d5_frugality_mean", "grounding_rate", "avg_elapsed_ms", "avg_total_tokens",
        ]
        present = []
        for k in preferred:
            if any(k in r["metrics"] for r in group):
                present.append(k)
        header = ["Solver", "Provider/Model", "N"] + present + ["Log"]
        lines.append("| " + " | ".join(header) + " |")
        lines.append("|" + "|".join(["---"] * len(header)) + "|")
        for r in group:
            vals = []
            for k in present:
                v = r["metrics"].get(k)
                vals.append(f"{v:.2f}" if isinstance(v, float) else (str(v) if v is not None else "-"))
            lines.append("| " + " | ".join([r["solver"], f"{r['provider']}:{r['model']}", str(r["samples"])] + vals + [r["file"]]) + " |")

        # Add automatic Delta row if latest baseline and latest harness both exist
        baselines = [r for r in group if r["solver"] == "baseline"]
        harnesses = [r for r in group if r["solver"] == "harness"]
        if baselines and harnesses:
            b, h = baselines[-1], harnesses[-1]
            deltas = []
            for k in present:
                bv, hv = b["metrics"].get(k), h["metrics"].get(k)
                if isinstance(bv, (int, float)) and isinstance(hv, (int, float)):
                    d = hv - bv
                    deltas.append(f"{d:+.2f}")
                else:
                    deltas.append("-")
            lines.append("| **Delta (H - B)** | latest vs latest | - | " + " | ".join(deltas) + " | - |")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize Inspect AI evaluation logs into Markdown.")
    parser.add_argument("paths", nargs="+", help="Log directories or .eval/.json files")
    parser.add_argument("-o", "--output", help="Optional Markdown file path to write")
    args = parser.parse_args(argv)
    rows = collect_logs(args.paths)
    report = format_markdown(rows)
    if args.output:
        Path(args.output).write_text(report + "\n", encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
