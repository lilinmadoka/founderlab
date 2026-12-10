# FounderLab v0.4: retired local Qwen Dev evaluation

Archived 2026-12-10. **Historical Dev diagnostics only. Do not use as contest evidence, a current benchmark, or a result for any other model.** Local inference was stopped; the candidate is not selected or frozen. No Holdout evaluation was started. No Holdout outputs, API secrets, raw model responses, prompts, or input/target texts are included here.

## What is preserved

- [Original paired baseline](BASELINE-SUMMARY.md): 39 Dev cases per arm (18 ContractNLI, 15 cross-document contradictions, 6 startup); Arm B = single prompt, Arm C = original Harness. The OpenAI-compatible label in the report refers to the local llama.cpp server, not an OpenAI model.
- [Numeric run records](DEV-SCORES.json): allowlisted per-case metrics with positional row numbers (not source IDs), plus original log hashes. Includes the six completed baseline cells, V1/V2 probes and the V3 temporal probe, and the **interrupted 15/18 ContractNLI candidate run**. The partial run is not a comparable full cell; the two other V3 candidate cells were not run. A failed infrastructure-only Startup attempt is excluded; genuine scored failures remain in the completed cells.
- [Baseline source hashes](BASELINE-SOURCE-HASHES.json) and [weight hashes](MODEL-WEIGHT-SHA256.txt) for provenance. Generation: Qwen2.5-1.5B-Instruct Q4_K_M for both arms; Startup judge: Qwen3-4B-Instruct-2507 Q4_K_M. Inspect AI 0.3.297.
- [V1](v1.patch), [V2](v2.patch), [V3](v3.patch): independent cumulative candidate snapshots against base `a5e5a6e32a61465347cd9609603e2ac4f742d8a5`. Do not apply them in sequence. Each touches only `agent_pipeline.py` and additive `test_app.py` changes. V3 SHA-256: `4adc12b934d23e8c2bc4b12c4d74bd07b405c20fd3d78ec3827d4fa7c61987e4`. V3 previously passed 58 production tests, 11 eval tests and the official SHA-256 integrity check. The archived snapshots are not merged into either active branch.

## Takeaways and restart guardrails

ContractNLI: exact grounding improved, but evidence span F1 fell. Cross-document contradictions regressed; citing both clauses did not reliably identify the operative one. Startup passed 1/6 per arm. Wall time mixed real timeouts and variable local CPU throughput; it is not founder time saved.

Gemini 3.8 Flash was tried separately: metadata succeeded, generation returned HTTP 503, and there is no Gemini score. API records here contain only that status. After explicit resumption and a working free API, establish a **fresh** same-model Dev baseline for both arms; do not mix old Qwen scores with it. Optimize on Dev only and freeze the chosen candidate before any one-time blind Holdout. Keep scorers, baseline prompts and datasets unchanged; do not inspect Holdout cases or raw outputs. Keep future checkpoints in version control, with separate model/run provenance and no credentials in the repository.
