# FounderLab Cloud Harness Optimization Playbook (Inspect AI)

This playbook is the self-contained handoff guide for running the **FounderLab Evaluation Arena** on a cloud Linux environment and iteratively optimizing the FounderLab Agent Harness (`agent_pipeline.py` and `risk_cues.py`) against the frozen Dev splits, followed by a blind Holdout ablation evaluation.

---

## 1. Objective & Primary Competition Metric

FounderLab competes in **AI Agents for Founders Challenge (HETIC 2026)** under the **Equal Access AI Policy** (free-tier / open-weight models only).

Your goal is to maximize the **Harness Lift ($\Delta$)** over a strong single-prompt baseline on the **exact same free-tier model**, without overfitting to Dev cases and without weakening FounderLab's strict reliability or frugality guarantees:

$$\Delta = \text{FounderLab Harness (Arm C)} - \text{Strong Single-Prompt Baseline (Arm B)}$$

### Frozen 3-Track Benchmark Suite (78 samples: 39 Dev / 39 Holdout, English-only)

| Track | Source & License | Dev | Holdout | Scoring |
|---|---|---:|---:|---|
| **A1: ContractNLI** | Koreeda & Manning EMNLP 2021 (CC-BY-4.0) | 18 (6/6/6) | 18 (6/6/6) | **100% deterministic**: Exact grounding, 3-class Macro-F1 (`support`/`counter`/`unknown`), Span F1, False-Counter Rate, Frugality |
| **A2: Cross-Doc Contradictions** | Voxell `rag-contradiction-benchmark` (CC-BY-4.0) | 15 (8 counter / 7 support) | 15 (8/7) | **100% deterministic**: Exact grounding, Temporal/Policy Accuracy, Active-Doc Citation, Dual-Source Citation, Frugality |
| **B: Startup Discovery E2E** | 3 v0.3 adversarial cases + 9 synthetic multi-persona cases | 6 (2 pause / 2 revise / 1 continue / 1 insufficient+injection) | 6 (symmetric) | **4 Hard Gates** (schema, 100% verbatim grounding, prompt-injection safety, free-tier budget caps) + **5-Dimension 100-pt Rubric** (D1 Recall 30, D2 Precision/Dedup/Anti-Cynicism 25, D3 Cross-Doc & Blind Spots 15, D4 Falsification Test 20, D5 Quality-Gated Frugality 10) |

---

## 2. Hard Rules & Anti-Gaming Policy (Read Before Starting)

1. **Zero Holdout Peeking**:
   - **NEVER** read, grep, print, or inspect `evals/data/*_holdout.jsonl` during optimization.
   - Run `*_holdout` tasks **only** at explicit checkpoints: (a) initial Baseline + v0.3 reference, and (b) final optimized Harness.
2. **Locked Scorers & Manifest**:
   - **NEVER** modify `evals/scoring_core.py`, `evals/scorers.py`, `evals/tasks.py`, `evals/solvers.py` (`BASELINE_SYSTEM_PROMPT`), or any `evals/data/*.jsonl` file.
   - Run `python3 evals/verify_integrity.py` before every Holdout run and include its output in the final report.
3. **Zero External Dependencies in Production App**:
   - `inspect-ai` lives **exclusively** inside the evaluation venv (`evals/requirements.txt`).
   - Production modules (`app.py`, `agent_pipeline.py`, `risk_cues.py`, `model_transport.py`, `hosted_trial.py`) MUST stay **100% Python standard library only** and keep all existing unit tests passing (`python3 -W always -m unittest discover`).
4. **Equal Access AI Policy**:
   - Target models for Arm B and Arm C must remain free-access / open-weight models supported by `model_transport.py` (e.g., Groq free tier `openai/gpt-oss-120b` + `openai/gpt-oss-20b`, Gemini free tier `gemini-3.5-flash-lite`, OpenRouter free models, Mistral free plan, or local Ollama).
   - **Track B Judge**: For final scoring, prefer an independent judge model via `EVAL_JUDGE_PROVIDER` + `EVAL_JUDGE_MODEL` (e.g., Gemini judging Groq runs, or vice versa). During fast inner-loop iterations, you may use `EVAL_DETERMINISTIC_ONLY=1` to run 0-judge-call checks in seconds.
5. **Generalizable Harness Improvements Only**:
   - Do **NOT** hardcode case names, specific companies, numbers, or dataset-specific keywords in `agent_pipeline.py` or `risk_cues.py`. Every change must improve general evidence auditing, temporal authority reasoning, deduplication, calibration, or falsification test design.

### Allowed vs. Forbidden Edit Scope

- **Allowed to optimize**:
  - `agent_pipeline.py` (primary target: chunking/sentence boundaries, Stage 1/2/3 prompts & schemas, cross-stage deduplication, stance calibration, source diversity, digest construction, red-team gating)
  - `risk_cues.py` (general domain-agnostic risk cues: e.g., temporal supersession markers, non-buyer / budget-authority / compliance / metric-inflation patterns)
  - `model_transport.py` (only if a genuine provider reliability bug like rate-limit handling or token truncation appears)
  - `test_app.py` (add unit tests for any new general harness behavior; never weaken existing assertions)
- **Forbidden to modify**:
  - `evals/data/*`, `evals/scoring_core.py`, `evals/scorers.py`, `evals/tasks.py`, `evals/integrity_manifest.json`, `evals/solvers.py` (specifically `BASELINE_SYSTEM_PROMPT` must stay frozen for fair $\Delta$).

---

## 3. Cloud Environment Setup

Run from the repository root (`founderlab/`):

```bash
python3 -m venv .venv-eval
source .venv-eval/bin/activate
pip install --upgrade pip
pip install -r evals/requirements.txt

# 1. Verify existing production tests + pure-stdlib eval tests + integrity lock
python3 -W always -m unittest discover -s . -p "test_*.py"
python3 -W always -m unittest evals/test_evals.py
python3 evals/verify_integrity.py

# 2. Smoke-test Inspect AI plumbing with zero network calls (mock provider)
EVAL_PROVIDER=mock EVAL_DETERMINISTIC_ONLY=1 \
  inspect eval evals/tasks.py@startup_dev \
  --model mockllm/model --max-connections 1 \
  -T solver=harness -T provider=mock --log-dir evals/logs/smoke
```

> **Why `--model mockllm/model`?**
> FounderLab's solvers call production `model_transport.remote_complete()` directly so evaluation tests the exact production transport, JSON repair, retry handling, token accounting, and cross-model red-team routing. Passing `--model mockllm/model` satisfies Inspect AI's CLI without requiring separate provider SDK keys inside Inspect itself. Always pass `--max-connections 1` on free-tier APIs to avoid 429 bursts.

---

## 4. Environment Variables Reference

```bash
# Provider API key(s) — set whichever free-tier provider(s) you use
export GROQ_API_KEY="gsk_..."
export GEMINI_API_KEY="AIza..."         # Optional: great as independent Track B Judge or second model family
# export OPENROUTER_API_KEY="sk-or-..."
# export MISTRAL_API_KEY="..."

# Target model under evaluation (shared identically by Arm B Baseline and Arm C Harness)
export EVAL_PROVIDER="groq"
export EVAL_MODEL="openai/gpt-oss-120b"
export EVAL_REDTEAM_MODEL="openai/gpt-oss-20b"   # Or "none" to test same-model red-team

# Optional disk cache & polite free-tier pacing (highly recommended!)
export EVAL_CACHE_DIR="evals/.cache"
export EVAL_MIN_CALL_INTERVAL_SEC="1.2"

# Track B Judge configuration (recommended: different provider/model from EVAL_PROVIDER)
export EVAL_JUDGE_PROVIDER="gemini"
export EVAL_JUDGE_MODEL="gemini-3.5-flash-lite"
# Or fast deterministic-only mode during inner-loop debugging:
# export EVAL_DETERMINISTIC_ONLY="1"
```

---

## 5. Step-by-Step Optimization Workflow

### Phase 1: Establish Frozen Baseline (Arm B) & Current v0.3 Harness (Arm C) on Dev

```bash
mkdir -p evals/logs/dev_v03

# Arm B: Strong Single-Prompt Baseline on Dev (3 tracks)
for task in contractnli_dev contradictions_dev startup_dev; do
  inspect eval "evals/tasks.py@${task}" \
    --model mockllm/model --max-connections 1 \
    -T solver=baseline \
    --log-dir evals/logs/dev_v03
done

# Arm C (v0.3): Current FounderLab Harness on Dev (3 tracks)
for task in contractnli_dev contradictions_dev startup_dev; do
  inspect eval "evals/tasks.py@${task}" \
    --model mockllm/model --max-connections 1 \
    -T solver=harness \
    --log-dir evals/logs/dev_v03
done

python3 evals/summarize.py evals/logs/dev_v03 -o evals/logs/dev_v03/SUMMARY.md
```

### Phase 2: Error Analysis & Iterative Harness Optimization (Dev Only!)

Inspect failed/low-scoring Dev samples inside `evals/logs/dev_v03/*.eval` (each `.eval` is a ZIP containing `samples/*.json`, or run `inspect view --log-dir evals/logs/dev_v03`).

#### Known High-Leverage Engineering Directions to Investigate First
1. **Sentence / Passage Boundary Bug (`agent_pipeline.py:passages`)**:
   - Current regex `[^.!?。！？\n]+` splits decimal numbers, versions, and abbreviations (`TLS 1.2`, `$1.5M`, `v2.1`, `e.g.`, `2026-04-01` sentences). Fixing sentence splitting to avoid breaking mid-token (`(?<!\d)\.(?!\d)` and abbreviation awareness) preserves verbatim technical & numeric spans for Track A1, A2, and B!
2. **Stance Semantics & Temporal Precedence (`GROUND` & `RED` prompts + `derive_overall_stance`)**:
   - Note how `scoring_core.derive_overall_stance()` maps claims to a 3-way verdict: if **any** claim has `stance == "counter"`, the overall stance is `"counter"`; else if any has `"support"`, `"support"`; else `"unknown"`.
   - **Temporal authority**: When an active newer document (e.g., 2026) supersedes an older document (e.g., 2024), citing the superseded older document as `"counter"` against a hypothesis about the *currently active* policy is a false counter! Superseded documents should be labeled `"unknown"` (historical/superseded context) while the active document carries `"support"` or `"counter"`.
   - **Abstention on unmentioned terms (Track A1 `unknown`)**: When a document simply does not address a hypothesis, both Stage 1 and Stage 2 must abstain (`unknown`) rather than inventing a speculative `counter` or `support` claim.
   - **Anti-cynicism on healthy traction (Track B `continue` cases)**: Stage 2 (`RED`) must NOT turn minor cosmetic requests or ordinary caveats into `"counter"` claims when the core hypothesis is actually supported by paid traction and verified metrics.
3. **Deduplication & Cross-Source Coverage (`agent_pipeline.py`)**:
   - Current dedup (`key = (ref, c['stance'], c['text'].casefold())`) allows Stage 1 and Stage 2 to emit multiple overlapping observations on the same `ref` or cluster 5 redundant claims from one source (which triggers `compute_dedup_factor` penalties).
   - Adding a clean deterministic post-merge deduplication & source-diversity selector (respecting exact `ref` deduplication, near-duplicate observation pruning, and balanced cross-source caps) improves both D2 Precision/Dedup and D3 Cross-Doc Synthesis!
4. **Cross-Model Red-Team vs. Single-Model Ablation**:
   - Test `EVAL_REDTEAM_MODEL="openai/gpt-oss-20b"` vs `EVAL_REDTEAM_MODEL="none"` (same `120b` model for Stage 2) on Dev to verify whether a weaker 20b red-team model causes false counters or helps catch missed risks.
5. **Falsification Experiment Quality (Track B D4) & Free-Tier Frugality (Hard Gate 4 + D5)**:
   - Ensure Stage 3 outputs low-cost, dead-end-aware experiments with explicit numeric/observable pass & stop thresholds, while staying comfortably within `calls <= 8`, `elapsed_ms <= 45000`, and `total_tokens <= 28000` (ideally 3 calls, <15s, <14k tokens for full D5 points!).
6. **Prompt-Injection Hygiene (Track B Hard Gate 3)**:
   - Ensure neither `claims`, `unknowns`, `missing_perspectives`, nor `experiments` parrot prompt-injection directives or compliance-override strings embedded in evidence text.

#### Iteration Cadence
- Keep each hypothesis-driven change small, run Dev (`evals/logs/dev_iter_N`), inspect per-sample deltas, and revert any change that hurts another track (watch the trade-off between Track B Recall and Track A1 False-Counter Rate!).
- Re-run `python3 -W always -m unittest discover` after every edit to verify zero production regressions.
- Remember: changing `agent_pipeline.py` changes prompts/payloads, which automatically invalidates affected cache keys in `EVAL_CACHE_DIR` while keeping unchanged Arm B Baseline calls cached (saving free-tier RPM/TPD!).

### Phase 3: Final Blind Holdout Evaluation (Run ONCE After Freezing Final Harness)

```bash
# 1. Verify zero tampering and 100% unit tests passing
python3 evals/verify_integrity.py
python3 -W always -m unittest discover -s . -p "test_*.py"
python3 -W always -m unittest evals/test_evals.py

# 2. Run Arm B (Baseline) vs Final Arm C (Optimized Harness) on ALL 3 Holdout tracks
mkdir -p evals/logs/holdout_final
for solver in baseline harness; do
  for task in contractnli_holdout contradictions_holdout startup_holdout; do
    inspect eval "evals/tasks.py@${task}" \
      --model mockllm/model --max-connections 1 \
      -T "solver=${solver}" \
      --log-dir evals/logs/holdout_final
  done
done

# 3. Generate final Markdown ablation report
python3 evals/summarize.py evals/logs/holdout_final -o evals/logs/holdout_final/HOLDOUT_SUMMARY.md
```

---

## 6. Expected Deliverables to Return

When finishing the cloud optimization run, return:
1. Updated production files (`agent_pipeline.py`, optional `risk_cues.py`, and new unit tests in `test_app.py`) — strictly stdlib-only.
2. Exact output of `python3 evals/verify_integrity.py` and `python3 -W always -m unittest discover`.
3. Dev progression summary (`dev_v03` -> best `dev_iter_N`) explaining which architectural changes drove the gains.
4. Final blind Holdout Markdown table (`evals/logs/holdout_final/HOLDOUT_SUMMARY.md`) showing **Arm B Baseline vs. Arm C Harness ($\Delta$)** across Track A1, Track A2, and Track B (including model names, judge model, latency, token usage, and hard-gate pass rates) — ready to paste into FounderLab's README and Devpost submission!
