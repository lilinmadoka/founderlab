#!/usr/bin/env python3
"""Verify SHA-256 integrity of locked Holdout datasets and scoring code.

Prevents accidental holdout leakage or scorer tampering during automated cloud optimization.
Usage:
  python3 evals/verify_integrity.py                # Verify against evals/integrity_manifest.json
  python3 evals/verify_integrity.py --write        # Regenerate manifest (maintainers only)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = EVALS_DIR / "integrity_manifest.json"

LOCKED_FILES = [
    "data/contractnli_holdout.jsonl",
    "data/contradictions_holdout.jsonl",
    "data/startup_holdout.jsonl",
    "scoring_core.py",
    "scorers.py",
    "solvers.py",
    "tasks.py",
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest() -> dict[str, str]:
    out = {}
    for rel in LOCKED_FILES:
        p = EVALS_DIR / rel
        if not p.exists():
            raise FileNotFoundError(f"Missing locked eval file: {p}")
        out[rel] = sha256_file(p)
    return out


def verify_manifest() -> tuple[bool, list[str]]:
    if not MANIFEST_PATH.exists():
        return False, [f"Missing manifest: {MANIFEST_PATH}"]
    expected = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    errors: list[str] = []
    for rel, exp_hash in expected.items():
        p = EVALS_DIR / rel
        if not p.exists():
            errors.append(f"MISSING: {rel}")
            continue
        actual = sha256_file(p)
        if actual != exp_hash:
            errors.append(f"MODIFIED: {rel} (expected {exp_hash[:12]}..., got {actual[:12]}...)")
    return (len(errors) == 0), errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="Write/update integrity_manifest.json")
    args = parser.parse_args(argv)
    if args.write:
        manifest = build_manifest()
        MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Wrote {MANIFEST_PATH} ({len(manifest)} locked files).")
        return 0
    ok, errors = verify_manifest()
    if ok:
        print(f"INTEGRITY OK: all {len(LOCKED_FILES)} locked Holdout datasets and scoring files match SHA-256 manifest.")
        return 0
    print("INTEGRITY CHECK FAILED:", file=sys.stderr)
    for err in errors:
        print("  -", err, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
