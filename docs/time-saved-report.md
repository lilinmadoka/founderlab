# Time-saved report · FounderLab v0.3.1 (pilot pending)

## Task and stop condition

A founder turns a realistic, noisy multi-source evidence pack (7 sources, ~1,230 words; see `docs/pilot-v03/`) into a reviewed decision brief containing supporting and counter-evidence with exact quotes, missing perspectives, material unknowns, a falsification experiment with stop criterion, and the founder's own decision and rationale.

Timing runs continuously from opening the case packet through saving and inspecting the exported brief, including import, model wait, quote checking, corrections, retries, and export.

## Measurement status

- **No human time savings are claimed yet.** Earlier v0.1/v0.2 planning estimates on 3-sentence snippets have been retired because 3-sentence inputs do not represent real founder synthesis work.
- Automated smoke timings measure software latency only, **never** founder time saved.
- Use the frozen blinded A/B/C protocol in [`docs/pilot-v03/protocol.md`](pilot-v03/protocol.md) to compare:
  - **A**: Manual review using a plain viewer/search and blank template;
  - **B**: Single-pass strong prompt on the exact same free model;
  - **C**: FounderLab v0.3.1 (3-stage grounding + red-team + experiments + human checkpoint).

Once 4–6 participants complete the protocol, replace this section with raw per-arm medians, ranges, critical-falsifier recall, quote precision, failures, and corrections.
