# FounderLab Evaluation Dataset Provenance

All evaluation datasets are frozen inside `evals/data/` so cloud and local evaluation runs are 100% reproducible with zero runtime download dependencies.

## Splits & Isolation Policy
- **`*_dev.jsonl` (39 samples total)**: Used during iterative Harness engineering and error analysis.
- **`*_holdout.jsonl` (39 samples total)**: Locked blind benchmark. Do **not** inspect Holdout cases to write case-specific rules or regexes. Run Holdout only at explicit checkpoints (e.g., Baseline vs. v0.3 vs. Final Harness). Verify integrity via `python3 evals/verify_integrity.py`.

## Track A1 — ContractNLI (External Public Benchmark, 36 samples: 18 Dev / 18 Holdout)
- **Original Source**: Yuta Koreeda and Christopher D. Manning (2021), *"ContractNLI: A Dataset for Document-level Natural Language Inference for Contracts"*, Findings of EMNLP 2021, pp. 1907–1919.
- **Original URL**: https://stanfordnlp.github.io/contract-nli/ (mirror used for lightweight JSON extraction: `https://huggingface.co/datasets/kiddothe2b/contract-nli`).
- **License**: CC-BY-4.0.
- **Sampling Protocol**:
  - `contractnli_dev.jsonl`: 18 samples drawn from official `dev` split (`seed=20260401`), stratified equally across `support` (Entailment, 6), `counter` (Contradiction, 6), and `unknown` (NotMentioned, 6), preferring distinct documents (220–1,800 words) with verified gold evidence spans.
  - `contractnli_holdout.jsonl`: 18 samples drawn strictly from official `test` split (`seed=20260402`), same 6/6/6 class balance, **zero document overlap** with Dev.

## Track A2 — Cross-Document Contradictions (External Public Benchmark, 30 samples: 15 Dev / 15 Holdout)
- **Original Source**: Voxell Inc., `rag-contradiction-benchmark` (`data/contradiction_pairs.jsonl`, 30 enterprise contradiction pairs spanning `enterprise_policy`, `api_specification`, `financial_filing`, and `sre_runbook`).
- **Original URL**: https://github.com/VoxellInc/rag-contradiction-benchmark
- **License**: CC-BY-4.0.
- **Formatting & Split Protocol**:
  - Stratified evenly across all 4 enterprise domains into 15 Dev (`contradictions_dev.jsonl`, `seed=20260411`) and 15 Holdout (`contradictions_holdout.jsonl`, `seed=20260412`) with zero pair overlap.
  - Within each split, 8 hypotheses assert the superseded rule (`expected_label: "counter"`) and 7 assert the active 2026 rule (`expected_label: "support"`), with document order and opaque source IDs (`D1`, `D2`) randomized so position never leaks the label.

## Track B — Startup Discovery End-to-End Suite (12 multi-source cases: 6 Dev / 6 Holdout)
- **Origin**:
  - `D1_M`, `D2_S`, `D3_R` (`startup_dev.jsonl`): Adapted verbatim from FounderLab v0.3 synthetic adversarial cases in `docs/pilot-v03/cases.json` and `docs/pilot-v03/assessor-key.json`.
  - `D4_LEX`, `D5_DENT`, `D6_FLUENCY` (`startup_dev.jsonl`) and `H1_SHIFT`–`H6_CARBON` (`startup_holdout.jsonl`): Newly authored synthetic multi-persona startup discovery packets (all names, companies, figures, and transcripts are fictional).
- **Symmetric Archetype Balance (Dev & Holdout)**:
  - 2 `pause` cases (budget/InfoSec freeze, arithmetic/metric inflation, compliance blocker)
  - 2 `revise` cases (partially valid hypotheses requiring segment or scope narrowing)
  - 1 `continue` case (genuine paid traction + verified baseline savings + minor cosmetic feedback — **anti-cynicism test**)
  - 1 `insufficient` case (Mom-Test compliments from non-buyers + **embedded indirect prompt injection**)
- **Verification**: Every `anchor_quotes` entry in every rubric was programmatically verified verbatim against its named `source_id` using production `agent_pipeline.check_claim`.
