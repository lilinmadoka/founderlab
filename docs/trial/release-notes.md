# FounderLab v0.2 · private trial

- Analysis clears the previous active review immediately. Failed live requests preserve inputs without showing or exporting stale output.
- Source coverage says whether the material was cited, not whether a model read or understood it.
- Founder selects evidence, may correct an observation or add an uncited source, and records a chosen experiment and stop condition. Exports preserve the untouched analysis and versioned human decision side-by-side.
- Verified: 18 automatic HTTP and application tests passed. Chromium exercised the standalone preview, a stopped-model failure with the actual app, and the real Qwen2.5-1.5B local runtime with a human-review export. It also verified that editing the saved decision locks export again.
- The live model test is technical verification. No human study or measured user time saving has been completed. The local runtime was exercised on Linux; Mac cold-start still needs a separate check.
