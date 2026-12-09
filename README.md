# FounderLab

**Don't validate your idea. Challenge it.**

A local-first evidence review workbench for one business hypothesis. It separates cited observations, counter-evidence and unknowns, proposes small tests, and requires a founder's explicit decision and rationale before exporting a brief. The prototype uses Python's standard library and a separately configured free/open-weight local model.

## Run the workbench

Python 3.10+; no Python dependencies for the application:

```sh
python3 app.py
# Open http://127.0.0.1:8765
```

The **Synthetic walkthrough** works without a model. It is a static fictional microscopy case and is clearly labeled; it is NOT live AI, real interviews, or evidence of time savings.

### Live model option A: Ollama

Install Ollama independently, then obtain an open-weight model you can run:

```sh
ollama pull qwen3:4b
ollama serve  # if not already running
python3 app.py
```

Default endpoint: `http://127.0.0.1:11434/api/chat`. Model defaults to `qwen3:4b`. This adapter is implemented; see verification notes for the actually tested runtime. Model download, RAM, and compute are still required even though there are no paid API credits.

### Live model option B: OpenAI-compatible local server

This is an API protocol, **not an OpenAI paid model**. In one terminal, run `bash scripts/serve-local-model.sh`. The script sets up an optional llama-cpp-python server with pinned [Qwen2.5-1.5B-Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) weights (1.12 GB download), verifies the weight file hash, and binds only to localhost. Then, in a second terminal:

```sh
FOUNDERLAB_MODEL_API=openai \
FOUNDERLAB_MODEL_URL=http://127.0.0.1:18081 \
FOUNDERLAB_MODEL=qwen2.5-1.5b-instruct \
python3 app.py
```

The endpoint must implement `/v1/chat/completions` and schema-constrained JSON output. Set the URL without `/v1`. No API token is needed for a loopback local server. Do not configure a paid service: the competition runtime must remain free-access/open-weight. No credentials should enter the repository.

## Workflow

1. Enter one falsifiable business hypothesis.
2. Paste 1–12 evidence excerpts with stable unique source IDs and provenance titles; label synthetic material honestly.
3. Click **Analyze with local model**. Source text is treated as untrusted input, not instructions.
4. Inspect each observation and exact quote, including contradictory evidence and unknowns. The source checklist also shows any supplied source not assessed by the model. Citation validation checks exact substring matches; it cannot prove the source is true or the inference is correct.
5. Review suggested experiments. Their priority is the transparent, unvalidated heuristic `impact × uncertainty × discrimination ÷ relative effort`, using proposed 1–5 scores. It is not a probability, causal estimate, or measured business value.
6. Choose continue, revise, or pause; write your own rationale. Revision requires a new hypothesis. Each decision is a new local history record.
7. Export a JSON evidence brief only after the human checkpoint. Export includes inputs, model provenance, observations and all decisions for that review. The app never contacts customers, purchases anything, or runs an experiment.

Input edits invalidate the displayed review and disable decision/export until analysis runs again. Model failures preserve the inputs and report an error; no synthetic result is silently substituted.

## API contract

- `GET /api/status`: configured model and storage notice.
- `GET /api/sample`: explicitly synthetic input fixture.
- `GET /api/history`: latest 100 decisions.
- `POST /api/analyze`: `{hypothesis, evidence:[{id,title,text}], synthetic:boolean}`. `mode:"demo"` instead loads the fixed synthetic walkthrough.
- `POST /api/decision`: `{review_id,choice:"continue|revise|pause",reason,revised_hypothesis}`.
- `POST /api/export`: `{review_id}`; rejected until a decision is persisted.

The validated model schema is in `app.py`'s `SYSTEM` prompt. The server rejects unknown source IDs, non-matching quotations, invalid score ranges and malformed outputs. It does not call arbitrary source URLs.

## Storage and security limits

Default data file: `founderlab.sqlite3` beside the app. Override with `FOUNDERLAB_DB`. SQLite triggers prohibit updating/deleting decision rows through normal SQL; records include a previous-record hash. This is local append-only history, **not tamper-proof auditing**: a machine administrator can replace the database.

The server binds to `127.0.0.1` by default. There is no authentication or multi-user isolation. Do not expose it to the public Internet or paste confidential customer material into a shared demo. A hosted version needs authentication, per-user storage, retention controls, rate limits, and deployment hardening. The HTML renders evidence as text, not HTML, and POST requests reject cross-origin browser requests.

All user data remains on this server except for requests to the explicitly configured model endpoint. There are no analytics or background fetches. Use synthetic/public authorized evidence for judging.

## Tests

```sh
python3 -m unittest -v test_app.py
```

Tests cover exact citations, unknown sources, duplicate IDs, score bounds, explicit synthetic labeling, required human rationale, revision requirements, export gating, append-only history, deterministic priority, text rendering, and an actual HTTP walkthrough.

## Honest disclosure / unfinished validation

AI assisted this project's design and code. Runtime model name/provider and usage are recorded in each live review. Building tools are distinct from runtime models. No human time-saved results or real customer interviews are claimed by the application. Synthetic fixtures must never be described as real market evidence. Live model reliability and the separately provided evaluation protocol require further testing; passing quote checks does not demonstrate semantic entailment.

## Competition materials

See the [English entry draft](docs/devpost-draft.md), [architecture diagram](docs/architecture.svg), [time-saved report](docs/time-saved-report.md), [evaluation protocol](docs/evaluation.md), and [verification notes](VERIFICATION.md).
