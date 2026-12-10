# FounderLab · Technical verification

## v0.3.1 regression results (2026-12-10)

| Command or check | Result |
|---|---|
| python3 -W error::ResourceWarning -m unittest discover -v (Python 3.12.16) | Ran 44 tests in 3.521s; OK |
| python3.13 -W error::ResourceWarning -m unittest discover -v (Python 3.13.5) | Ran 44 tests in 3.110s; OK |
| node --check on the script from both the served and offline HTML | Both passed |
| scripts/export-offline-trial.py, then scripts/browser-smoke.py on the exported HTML with Chromium 158.0.8127.0 | Passed; imported all three released case files, preserving the ID, title and exact body of each of 21 sources; omission filtering, failure lock, exports and zero offline HTTP requests verified |

Unit regressions demonstrate exact source spans for a short budget-denial sentence in both evidence stages, bounded schema repair, and separate preview limits for live inference. For each of the three released long cases the batcher plans five batches with 4,096 context tokens (11 logical calls including experiment design), or one batch with 16,384 (3 logical calls, excluding retries). The number of transport attempts can be higher; this is not a remote throughput or time-saving result.

Groq and the pinned OpenRouter Free preset passed **mocked** HTTP checks only. There was no real remote-credential run, no real Apple Silicon Ollama 7B/8B run, and no Spaces deployment. The [time-saved report](docs/time-saved-report.md) still has no participant data.

### Supplemental v0.3.1 local software smoke

The [raw stage trace](review/v0.3.1-local-smoke.json) records a Linux CPU run using the small Qwen2.5-1.5B GGUF model and 16,384 context tokens. These supplemental runs used a near-final build before the last extreme-whitespace citation edge case was hardened; that fix has a separate unit regression. The frozen fictional texts do not exercise that edge.

| Case | Model requests | Elapsed software time | Sources processed | Exact quote spans |
|---|---:|---:|---:|---:|
| M | 3 | 87.16 s | 7/7 | 5/5 |
| R | 3 | 89.89 s | 7/7 | 5/5 |
| S | 3 | 92.15 s | 7/7 | 5/5 |

In microscopy the model still did not report the zero-budget counterclaim; the separate English rule cue pointed to the original buyer note (M5). In the restaurant case the model cited only R1 even though it received all seven sources. Larger batches can reduce citation diversity because each batch has a bounded number of findings. These are structural and runtime checks, not evidence of semantic reliability. Do not use this small-model run as the final competition showcase. Longer-context batching reduces the number of requests, but it does not guarantee a fit under any particular account's token-per-minute quota.

## Historical v0.3 run (before the v0.3.1 fixes)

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

No human end-to-end timing or market validation in this historical run. No remote credential test, public hosted service, Mac Metal or real Ollama test, paid model requirement, or final submission. The existing v0.1 MP4 is not a v0.3 recording.
