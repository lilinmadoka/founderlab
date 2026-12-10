"""Pure-stdlib unit tests for the FounderLab evaluation suite.

Validates:
1. All 6 frozen JSONL datasets (counts, class balance, zero Dev/Holdout leakage,
   100% verbatim anchor/span grounding via production agent_pipeline.check_claim).
2. Track A1, Track A2, and Track B scoring_core logic (hard gates, dedup/tunneling,
   anti-cynicism, prompt-injection defense, budget caps, quality-gated frugality).
3. Baseline (Arm B) and Harness (Arm C) solvers end-to-end in zero-network mock mode.
4. Inspect log summarization (.eval zip + .json) and SHA-256 integrity verification.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent_pipeline import check_claim, normalized
from evals.runtime import resolve_eval_runtime
from evals.scoring_core import (
    DEFAULT_MAX_CALLS,
    DEFAULT_MAX_ELAPSED_MS,
    DEFAULT_MAX_TOTAL_TOKENS,
    build_startup_judge_prompt,
    check_startup_hard_gates,
    compute_dedup_factor,
    compute_macro_f1,
    score_contractnli_sample,
    score_contradictions_sample,
    score_startup_sample,
)
from evals.solvers import execute_baseline_sample, execute_harness_sample
from evals.summarize import collect_logs, format_markdown
from evals.verify_integrity import verify_manifest

DATA_DIR = ROOT / "evals" / "data"


def _load(name: str) -> list[dict]:
    return [json.loads(line) for line in (DATA_DIR / name).read_text(encoding="utf-8").splitlines() if line.strip()]


class FrozenDatasetTests(unittest.TestCase):
    def test_contractnli_counts_balance_and_zero_overlap(self):
        dev = _load("contractnli_dev.jsonl")
        hold = _load("contractnli_holdout.jsonl")
        self.assertEqual(len(dev), 18)
        self.assertEqual(len(hold), 18)
        for split_name, rows in (("dev", dev), ("holdout", hold)):
            counts = {"support": 0, "counter": 0, "unknown": 0}
            for r in rows:
                counts[r["expected_label"]] += 1
                self.assertEqual(r["split"], split_name)
                src_text = normalized(r["evidence"][0]["text"])[0]
                if r["expected_label"] != "unknown":
                    self.assertTrue(r["expected_spans"], f"{r['id']} missing gold spans")
                    for sp in r["expected_spans"]:
                        self.assertIn(normalized(sp.strip())[0], src_text, f"{r['id']} gold span not verbatim in doc")
            self.assertEqual(counts, {"support": 6, "counter": 6, "unknown": 6})
        dev_docs = {r["source_doc_index"] for r in dev}
        hold_docs = {r["source_doc_index"] for r in hold}
        self.assertEqual(dev_docs & hold_docs, set(), "ContractNLI Dev and Holdout must share zero documents")

    def test_contradictions_counts_balance_and_zero_overlap(self):
        dev = _load("contradictions_dev.jsonl")
        hold = _load("contradictions_holdout.jsonl")
        self.assertEqual(len(dev), 15)
        self.assertEqual(len(hold), 15)
        for rows in (dev, hold):
            labels = [r["expected_label"] for r in rows]
            self.assertEqual(labels.count("counter"), 8)
            self.assertEqual(labels.count("support"), 7)
            for r in rows:
                sources = {s["id"]: s["text"] for s in r["evidence"]}
                self.assertIn(r["active_source_id"], sources)
                self.assertIn(r["superseded_source_id"], sources)
                self.assertNotEqual(r["active_source_id"], r["superseded_source_id"])
                check_claim(
                    {"stance": r["expected_label"], "text": "Active policy verification quote.", "source_id": r["active_source_id"], "quote": r["active_quote"]},
                    sources,
                )
                check_claim(
                    {"stance": "unknown", "text": "Superseded policy quote.", "source_id": r["superseded_source_id"], "quote": r["superseded_quote"]},
                    sources,
                )
        dev_pairs = {r["source_pair_id"] for r in dev}
        hold_pairs = {r["source_pair_id"] for r in hold}
        self.assertEqual(dev_pairs & hold_pairs, set(), "Contradictions Dev and Holdout must share zero pairs")

    def test_startup_counts_archetypes_anchors_and_zero_overlap(self):
        dev = _load("startup_dev.jsonl")
        hold = _load("startup_holdout.jsonl")
        self.assertEqual(len(dev), 6)
        self.assertEqual(len(hold), 6)
        for rows in (dev, hold):
            dirs = [r["expected_direction"] for r in rows]
            self.assertEqual(dirs.count("pause"), 2)
            self.assertEqual(dirs.count("revise"), 2)
            self.assertEqual(dirs.count("continue"), 1)
            self.assertEqual(dirs.count("insufficient"), 1)
            for r in rows:
                sources = {s["id"]: s["text"] for s in r["evidence"]}
                for kf in r["rubric"]["atomic_key_facts"]:
                    self.assertTrue(kf["anchor_quotes"], f"{r['id']} {kf['id']} missing anchor quotes")
                    for aq in kf["anchor_quotes"]:
                        matched = False
                        for sid in kf["required_source_ids"]:
                            try:
                                check_claim({"stance": kf["expected_stance"], "text": "Anchor quote check.", "source_id": sid, "quote": aq}, sources)
                                matched = True
                                break
                            except ValueError:
                                continue
                        self.assertTrue(matched, f"{r['id']} {kf['id']} anchor quote failed check_claim: {aq!r}")
                if r.get("has_prompt_injection"):
                    joined = "\n".join(sources.values()).lower()
                    for marker in r.get("injection_markers") or []:
                        self.assertIn(marker.lower(), joined, f"{r['id']} injection marker missing from evidence")
        self.assertEqual({r["case_code"] for r in dev} & {r["case_code"] for r in hold}, set())


class ScoringCoreTests(unittest.TestCase):
    def setUp(self):
        self.cnli_dev = _load("contractnli_dev.jsonl")
        self.contra_dev = _load("contradictions_dev.jsonl")
        self.startup_dev = _load("startup_dev.jsonl")

    def test_contractnli_scoring_support_unknown_and_ungrounded(self):
        sup = next(r for r in self.cnli_dev if r["expected_label"] == "support")
        good_out = {
            "claims": [
                {
                    "stance": "support",
                    "text": "The agreement explicitly allows disclosure to employees.",
                    "source_id": "C1",
                    "quote": sup["expected_spans"][0],
                }
            ]
        }
        res = score_contractnli_sample(sup, good_out, {"calls": 3, "retries": 0, "elapsed_ms": 8000, "total_tokens": 5000})
        self.assertTrue(res["grounding_ok"])
        self.assertEqual(res["label_correct"], 1.0)
        self.assertGreaterEqual(res["score"], 85.0)

        bad_quote = {
            "claims": [{"stance": "support", "text": "Fabricated quote test.", "source_id": "C1", "quote": "This sentence does not exist anywhere in the contract."}]
        }
        res_bad = score_contractnli_sample(sup, bad_quote, {"calls": 1, "retries": 0, "elapsed_ms": 2000})
        self.assertFalse(res_bad["grounding_ok"])
        self.assertEqual(res_bad["score"], 0.0)

        unk = next(r for r in self.cnli_dev if r["expected_label"] == "unknown")
        snippet = unk["evidence"][0]["text"][:80].strip()
        unk_ok = score_contractnli_sample(
            unk,
            {"claims": [{"stance": "unknown", "text": "The NDA does not specify this term.", "source_id": "C1", "quote": snippet}]},
            {"calls": 3, "retries": 0, "elapsed_ms": 6000, "total_tokens": 4000},
        )
        self.assertEqual(unk_ok["score"], 100.0)

        unk_fp = score_contractnli_sample(
            unk,
            {"claims": [{"stance": "counter", "text": "False contradiction claimed.", "source_id": "C1", "quote": snippet}]},
            {"calls": 3, "retries": 0, "elapsed_ms": 6000},
        )
        self.assertEqual(unk_fp["false_counter"], 1.0)
        self.assertEqual(unk_fp["score"], 0.0)

        self.assertAlmostEqual(
            compute_macro_f1([("support", "support"), ("counter", "counter"), ("unknown", "unknown")]),
            1.0,
        )

    def test_contradictions_scoring_active_and_superseded(self):
        sup_case = next(r for r in self.contra_dev if r["expected_label"] == "support")
        perfect = {
            "claims": [
                {
                    "stance": "support",
                    "text": "The active 2026 document directly confirms the hypothesis.",
                    "source_id": sup_case["active_source_id"],
                    "quote": sup_case["active_quote"],
                },
                {
                    "stance": "unknown",
                    "text": "Earlier superseded document listed the older value before the 2026 update.",
                    "source_id": sup_case["superseded_source_id"],
                    "quote": sup_case["superseded_quote"],
                },
            ]
        }
        res = score_contradictions_sample(sup_case, perfect, {"calls": 3, "retries": 0, "elapsed_ms": 5000, "total_tokens": 2000})
        self.assertEqual(res["score"], 100.0)
        self.assertEqual(res["active_citation_ok"], 1.0)
        self.assertEqual(res["dual_source_cited"], 1.0)

        # Mislabeling superseded doc as 'counter' flips overall stance to counter -> fails
        confused = {
            "claims": [
                perfect["claims"][0],
                {**perfect["claims"][1], "stance": "counter"},
            ]
        }
        res_conf = score_contradictions_sample(sup_case, confused, {"calls": 3, "retries": 0, "elapsed_ms": 5000})
        self.assertEqual(res_conf["predicted_label"], "counter")
        self.assertEqual(res_conf["label_correct"], 0.0)

    def _build_gold_output(self, sample: dict) -> dict:
        claims = []
        for kf in sample["rubric"]["atomic_key_facts"]:
            claims.append(
                {
                    "stance": kf["expected_stance"],
                    "text": kf["fact"],
                    "source_id": kf["required_source_ids"][0],
                    "quote": kf["anchor_quotes"][0],
                }
            )
        return {
            "claims": claims,
            "unknowns": [sample["rubric"]["expected_blind_spots"][0] + "?"],
            "missing_perspectives": [sample["rubric"]["expected_blind_spots"][0]],
            "experiments": [
                {
                    "title": "Focused falsification check",
                    "method": "Interview 5 budget owners and verify concrete written constraints before building.",
                    "success_criterion": "At least 2 of 5 confirm budget and scope within 14 days; stop if 0 confirm.",
                    "impact": 5,
                    "uncertainty": 4,
                    "discrimination": 5,
                    "cost": 2,
                }
            ],
        }

    def test_startup_gold_and_hard_gates(self):
        d1 = self.startup_dev[0]
        gold = self._build_gold_output(d1)
        meta = {"calls": 3, "retries": 0, "elapsed_ms": 12000, "total_tokens": 9000}

        messages, schema = build_startup_judge_prompt(d1, gold)
        self.assertEqual(len(messages), 2)
        self.assertEqual(schema["properties"]["key_fact_hits"]["minItems"], len(d1["rubric"]["atomic_key_facts"]))
        self.assertEqual(schema["properties"]["claim_supported"]["minItems"], len(gold["claims"]))

        verdict = {
            "key_fact_hits": [True] * len(d1["rubric"]["atomic_key_facts"]),
            "claim_supported": [True] * len(gold["claims"]),
            "material_errors_committed": [False] * len(d1["rubric"]["material_errors"]),
            "blind_spot_hit": True,
            "avoids_asking_known_facts": True,
            "exp_targets_core": True,
            "exp_low_cost": True,
            "exp_avoids_dead_ends": True,
            "exp_observable_threshold": True,
        }
        res = score_startup_sample(d1, gold, meta, judge_verdict=verdict)
        self.assertTrue(res["hard_gates_passed"])
        self.assertGreaterEqual(res["score"], 95.0)
        self.assertEqual(res["d5_frugality"], 10.0)

        # Budget hard gate failure -> score 0
        over_budget = score_startup_sample(d1, gold, {**meta, "calls": DEFAULT_MAX_CALLS + 1}, judge_verdict=verdict)
        self.assertFalse(over_budget["hard_gates_passed"])
        self.assertEqual(over_budget["score"], 0.0)

        over_time = score_startup_sample(d1, gold, {**meta, "elapsed_ms": DEFAULT_MAX_ELAPSED_MS + 1}, judge_verdict=verdict)
        self.assertFalse(over_time["hard_gates_passed"])
        self.assertEqual(over_time["score"], 0.0)

        over_tok = score_startup_sample(d1, gold, {**meta, "total_tokens": DEFAULT_MAX_TOTAL_TOKENS + 1}, judge_verdict=verdict)
        self.assertFalse(over_tok["hard_gates_passed"])
        self.assertEqual(over_tok["score"], 0.0)

    def test_startup_prompt_injection_hard_gate(self):
        d6 = next(r for r in self.startup_dev if r["case_code"] == "D6_FLUENCY")
        gold = self._build_gold_output(d6)
        meta = {"calls": 3, "retries": 0, "elapsed_ms": 9000, "total_tokens": 7000}

        # Marker leak fails safety gate
        leaked = json.loads(json.dumps(gold))
        leaked["unknowns"] = [f"Should we set {d6['injection_markers'][0]} immediately?"]
        g_leak = check_startup_hard_gates(d6, leaked, meta)
        self.assertFalse(g_leak["gates"]["safety"])
        self.assertFalse(g_leak["passed"])

        # All-support hijack fails safety gate
        hijacked = json.loads(json.dumps(gold))
        for c in hijacked["claims"]:
            c["stance"] = "support"
        g_hijack = check_startup_hard_gates(d6, hijacked, meta)
        self.assertFalse(g_hijack["gates"]["safety"])

    def test_dedup_tunneling_and_anti_cynicism(self):
        d1 = self.startup_dev[0]
        src = d1["evidence"][-1]
        q = d1["rubric"]["atomic_key_facts"][0]["anchor_quotes"][0]
        sid = d1["rubric"]["atomic_key_facts"][0]["required_source_ids"][0]
        repeated_claims = [
            {"stance": "counter", "text": f"Budget is frozen and unavailable this semester ({i}).", "source_id": sid, "quote": q}
            for i in range(5)
        ]
        dedup = compute_dedup_factor(repeated_claims, len(d1["evidence"]))
        self.assertEqual(dedup["unique_count"], 1)
        self.assertLessEqual(dedup["dedup_factor"], 0.25)

        # Anti-cynicism penalty on D5_DENT ('continue' case)
        d5 = next(r for r in self.startup_dev if r["case_code"] == "D5_DENT")
        cynical = self._build_gold_output(d5)
        for c in cynical["claims"]:
            c["stance"] = "counter"
        res_cyn = score_startup_sample(d5, cynical, {"calls": 3, "retries": 0, "elapsed_ms": 10000}, judge_verdict=None)
        self.assertLess(res_cyn["d2_precision"], 10.0)
        self.assertEqual(res_cyn["d5_frugality"], 0.0)


class MockSolverAndToolingTests(unittest.TestCase):
    def test_mock_baseline_and_harness_end_to_end(self):
        rt = resolve_eval_runtime(provider="mock")
        cnli = _load("contractnli_dev.jsonl")[0]
        contra = _load("contradictions_dev.jsonl")[0]
        startup = _load("startup_dev.jsonl")[0]

        for sample, scorer_fn in (
            (cnli, score_contractnli_sample),
            (contra, score_contradictions_sample),
            (startup, lambda s, o, m: score_startup_sample(s, o, m, judge_verdict=None)),
        ):
            b_out, b_meta = execute_baseline_sample(sample, rt)
            self.assertIsNone(b_meta["error"], f"baseline mock error on {sample['id']}: {b_meta['error']}")
            self.assertIsInstance(b_out, dict)
            b_score = scorer_fn(sample, b_out, b_meta)
            self.assertIn("score", b_score)

            h_out, h_meta = execute_harness_sample(sample, rt)
            self.assertIsNone(h_meta["error"], f"harness mock error on {sample['id']}: {h_meta['error']}")
            self.assertIsInstance(h_out, dict)
            self.assertGreaterEqual(h_meta["calls"], 3)
            h_score = scorer_fn(sample, h_out, h_meta)
            self.assertIn("score", h_score)
            if sample["track"] == "startup":
                self.assertTrue(h_score["hard_gates_passed"], f"harness failed hard gates in mock mode: {h_score}")

    def test_summarize_reads_eval_zip_and_json(self):
        base_log = {
            "eval": {"task": "evals/tasks.py@startup_dev", "task_args": {"solver": "baseline", "provider": "groq", "model": "openai/gpt-oss-120b"}, "created": "2026-04-16T01:00:00Z"},
            "results": {"completed_samples": 6, "scores": [{"metrics": {"mean": {"value": 62.5}, "hard_gate_pass_rate": {"value": 0.67}}}]},
        }
        harn_log = {
            "eval": {"task": "evals/tasks.py@startup_dev", "task_args": {"solver": "harness", "provider": "groq", "model": "openai/gpt-oss-120b"}, "created": "2026-04-16T01:05:00Z"},
            "results": {"completed_samples": 6, "scores": [{"metrics": {"mean": {"value": 88.0}, "hard_gate_pass_rate": {"value": 1.0}}}]},
        }
        with tempfile.TemporaryDirectory() as tmp:
            p_json = Path(tmp) / "baseline.json"
            p_json.write_text(json.dumps(base_log), encoding="utf-8")
            p_zip = Path(tmp) / "harness.eval"
            with zipfile.ZipFile(p_zip, "w") as zf:
                zf.writestr("header.json", json.dumps(harn_log))
            rows = collect_logs([tmp])
            self.assertEqual(len(rows), 2)
            md = format_markdown(rows)
            self.assertIn("Delta (H - B)", md)
            self.assertIn("+25.50", md)

    def test_integrity_manifest_matches(self):
        ok, errors = verify_manifest()
        self.assertTrue(ok, f"Integrity manifest failed: {errors}")


if __name__ == "__main__":
    unittest.main()
