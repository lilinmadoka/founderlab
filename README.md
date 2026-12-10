# FounderLab

**Don't validate your idea. Challenge it.**

**Start here for independent review:** [competition background, rubric, files and review brief](REVIEW.md).

A local-first evidence review workbench for one business hypothesis. It separates cited observations, counter-evidence and unknowns, proposes small tests, and requires a founder's explicit decision and rationale before exporting a brief. The prototype uses Python's standard library and a separately configured free/open-weight local model.

## Run FounderLab v0.3.1

The default app requires Python 3.10+ and no application libraries.

```sh
python3 app.py
# Open http://127.0.0.1:8765
```

Click **Synthetic walkthrough** to try the workbench without a model. For an actual free model, start the pinned localhost runner and follow the [runtime guide](docs/v03-runtime.md). Optional Groq and pinned OpenRouter Free routes are synthetic-only, explicitly selected, and not verified with live credentials. No default cloud fallback.

## Workflow

1. Enter a falsifiable hypothesis. Optionally write your initial judgment or threshold **before** the AI review; the checkpoint lets you compare your starting position with the findings.
2. Add up to 20 original excerpts (up to 80,000 characters combined), or use the browser's bulk importer for text, Markdown or CSV notes. Review auto-separated source IDs and titles before analyzing. Sample loading asks before replacing non-empty user evidence.
3. Start a live review. Evidence grounding selects original passage IDs and validates exact quotes/offsets. A second evidence pass looks for counterevidence in original text; a third uses a bounded evidence digest to propose falsification tests. Inspect the stage trace, rejected citations, and unreferenced sources. **Processed** means included in evidence-stage requests, not understood or verified. A matching quote proves provenance, not that it supports the conclusion. Rule cues are exact passages selected by explainable English wording patterns, not model findings or truth.
4. Record continue/revise/pause, supporting evidence, multiple corrections if needed, the next test and a stop/revisit condition. Export JSON for audit or a human-readable Markdown brief; the browser print menu can save a PDF. The app does not contact customers or run the test. Saved reviews are viewable and re-exportable from history.
5. New analysis locks old active results. It never substitutes synthetic prose for failed live inference. Older saved decisions remain accessible in history, separately from the current editor.

See [architecture](docs/architecture.svg), [long synthetic evaluation cases](docs/pilot-v03/) and the [technical replay command](docs/v03-runtime.md#replay-the-technical-cases). Technical timings do not establish human time saved.

## Storage and security limits

Default data file: `founderlab.sqlite3` beside the app. Override with `FOUNDERLAB_DB`. SQLite triggers prohibit updating/deleting decision rows through normal SQL; records include a previous-record hash. This is local append-only history, **not tamper-proof auditing**: a machine administrator can replace the database.

The main local server binds to `127.0.0.1` by default. It has no authentication or multi-user isolation. Do not expose it to the public Internet or paste confidential customer material into a shared demo. A hosted version needs authentication, per-user storage, retention controls, rate limits, and deployment hardening. The HTML renders evidence as text, not HTML, and POST requests reject cross-origin browser requests.

All user data remains on this server except for requests to the explicitly configured model endpoint. There are no analytics or background fetches. Use synthetic/public authorized evidence for judging.

## Tests

```sh
python3 -m unittest -v
```

Tests cover exact citations, unknown sources, duplicate IDs, score bounds, explicit synthetic labeling, required human rationale, revision requirements, export gating, append-only history, deterministic priority, text rendering, and an actual HTTP walkthrough.

## Honest disclosure / unfinished validation

AI assisted this project's design and code. Runtime model name/provider and usage are recorded in each live review. Building tools are distinct from runtime models. No human time-saved results or real customer interviews are claimed by the application. Synthetic fixtures must never be described as real market evidence. Live model reliability and the separately provided evaluation protocol require further testing; passing quote checks does not demonstrate semantic entailment.

## Quick no-install trial

Open the delivered `FounderLab-v0.3-Trial.html` in a browser or generate one with `python3 scripts/export-offline-trial.py FounderLab-v0.3-Trial.html`. Choose **Synthetic walkthrough** to exercise the same review, correction, decision and export controls on a fictional case. **Simulate model unavailable** tests failure behavior without a model. The standalone page has no server, model or network and keeps state only until closed or reloaded. It is not evidence of live model accuracy or time savings. See the [five-minute trial guide](docs/trial/start-here-zh.md) and [new long-case pilot materials](docs/pilot-v03/).

Planning a disposable, synthetic-only evaluation preview? See the [Spaces guide](README_SPACES.md). No hosted service is deployed.

## Competition materials

See the [English entry draft](docs/devpost-draft.md), [architecture diagram](docs/architecture.svg), [time-saved report](docs/time-saved-report.md), [evaluation protocol](docs/evaluation.md), and [verification notes](VERIFICATION.md).
