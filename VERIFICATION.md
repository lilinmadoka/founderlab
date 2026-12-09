# FounderLab v0.3 · Technical verification

- **32 automated tests passed**, including HTTP/SQLite history, version binding, exact citation offsets, the 20-source near-80,000-character simulated-transport test, isolated synthetic sessions, and mocked Groq transport. The 80,000-character test was not a real model run.
- Chromium verified the offline and model-unavailable browser workflows: bulk/CSV, overwrite safety, Unicode highlighting, precommitment, multiple corrections, follow-up versions, and JSON/Markdown export. Offline emitted no HTTP requests.
- Three actual model runs below used the free local Qwen2.5-1.5B-Instruct GGUF on Linux CPU. No silent fixture fallback, no paid API. See [machine-readable traces and counts](review/v0.3-technical-results.json).

| Case | Words | Software time | Source coverage | Exact claim spans | Exact rule cues |
|---|---:|---:|---:|---:|---:|
| M | 1223 | 110.46 s | 7/7 | 16/16 | 4 |
| R | 1238 | 133.72 s | 7/7 | 23/23 | 1 |
| S | 1239 | 126.03 s | 7/7 | 25/25 | 0 |

Processed means the original passages were included in the evidence passes, not that they were understood. Exact spans prove a quotation's origin, **not** interpretation or decision quality. English rule cues are separately labeled; they are not model discoveries.

- **M:** The model cited the buyer's note but missed the decisive budget constraint. A rule cue surfaced the exact zero-budget passage. The [replay export](review/v0.3-long-case-example.json) keeps the actual live model output and a scripted human correction separate.
- **R:** The model surfaced repeated manual work for changing specials from the chef's evidence. Other interpretations were imprecise; this is not a pass on all assessor criteria.
- **S:** The model quoted assisted approval durations and some privacy context, but did not establish both the correct matched-time comparison and the specific unauthorized transfer. The exact-quote check did not solve this semantic problem.

No human end-to-end timing or market validation. No remote credential test, public hosted service, Mac Metal or real Ollama test, paid model requirement, or final submission. The existing v0.1 MP4 is not a v0.3 recording.
