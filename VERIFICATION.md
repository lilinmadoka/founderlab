# Verification

**Current v0.2:** [release checks and limits](docs/trial/release-notes.md). Eighteen tests passed, plus three browser paths (offline, model unavailable, live local model). The older v0.1 technical record follows for provenance.

# Prototype verification (v0.1) — 2026-12-09 UTC

## Automated application checks

`python3 -m unittest -v test_app.py`: **14 passed**. Actual HTTP flow included, not only function-level checks. `node --check` on inline browser JavaScript passed.

Covered: synthetic-mode disclosure, exact quotes, source IDs, duplicate source rejection, score bounds, required rationale, required revised hypothesis, export-before-decision rejection, append-only decision trigger/hash chain, deterministic score, text-only HTML rendering, cross-origin rejection, failed model call not substituted with demo, and source-ID-constrained JSON schema.

## Live open-weight runtime smoke

Executed locally against llama-cpp-python's OpenAI-compatible endpoint, Qwen2.5-1.5B-Instruct GGUF, CPU, context 4096, four threads. Model download/provisioning was handled separately. No paid inference API.

The first run failed schema validation and the second failed source-ID validation. Both were rejected rather than displayed as successful analysis. After dynamic source-ID enums and prompt revision, one smoke run passed structure and exact-quotation validation in **39.81 seconds**, with **382 prompt tokens / 281 completion tokens**.

**This is plumbing verification, not quality verification.** The passing output was weak: it repeated the hypothesis as an unknown, missed clear counter-evidence, and proposed checking budget information already in the inputs. It is not evidence of business value, reliable semantic reasoning, or human time savings. The static synthetic walkthrough is stronger because it is hand-authored and must never be passed off as model output. A stronger free model and measured semantic evaluation are still needed.

The Ollama adapter is implemented and unit-tested with a mocked response; a real Ollama run was not verified in this pass. The browser workflow was verified separately. No public service deployment, real user testing, or competition submission was performed during these tests.

## Final coverage safeguard

The UI now lists every supplied source independently of model output, marking uncited sources as **not assessed by model** and showing their original text. This prevents a sparse but schema-valid result from concealing omitted sources; it does not invent missing conclusions. A corresponding automated test passed. A final prompt improvement emphasizes buyer authority, budget and already-known facts, and was exercised in the browser smoke run below.

## Browser end-to-end check

The latest build was opened in a headless Chromium browser. On the fictional microscopy case, live local model analysis passed structural and exact-source checks in **17.78s** (one call; **416 prompt / 268 completion tokens**). The model omitted the procurement note; the checklist exposed that omission. The scripted reviewer inspected the evidence, recorded a revised hypothesis and rationale, and downloaded a verified JSON brief. Export was disabled before saving a decision, and the revision appeared in history afterward. This is a scripted product demonstration, not a human study.
