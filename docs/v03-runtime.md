# FounderLab v0.3 · live model routes for reviewers

## Use the verified type of local setup first

Use Python 3.10 or newer. The app needs no libraries. In one terminal, run `bash scripts/serve-local-model.sh`. It starts a localhost-only llama-cpp-python server with a hash-pinned Qwen2.5-1.5B-Instruct GGUF weight download (1.12 GB). Set `FOUNDERLAB_MODEL_THREADS` if appropriate. The default 4096-token local context is not a license to truncate the source pack silently; the review trace reports what the live pipeline actually processed. The runner attempts the upstream Metal wheel on Apple Silicon and verifies GPU offload capability; this path is not independently tested on a Mac in this release. If needed, try documented Apple-supported Python versions or choose Ollama. On Linux, the CPU route uses the pinned runtime.

In a second terminal:

```sh
FOUNDERLAB_MODEL_API=openai \
FOUNDERLAB_MODEL_URL=http://127.0.0.1:18081 \
FOUNDERLAB_MODEL=qwen2.5-1.5b-instruct \
python3 app.py
```

“OpenAI-compatible” here describes the protocol, not the vendor: this local path doesn't contact OpenAI. For Ollama, set the local URL and model ID instead and use `FOUNDERLAB_MODEL_API=ollama`. Availability and model quality differ between setups. Do not expose this single-workspace server to an untrusted network.

## Optional hosted test route: Groq, explicitly selected, synthetic packs only

The code includes an opt-in adapter for one hosted provider; no local request is silently forwarded. To test a no-cost hosted option, the operator must already have a Groq project on a no-charge plan and check the [current model access and rate limits](https://console.groq.com/docs/rate-limits). Example model: `openai/gpt-oss-20b` if the project allows it. The app cannot verify billing settings. Set your key through your terminal's secret manager or environment, never a repository, webpage, screenshot or chat message. Start with:

```sh
FOUNDERLAB_ALLOW_REMOTE=1 FOUNDERLAB_MODEL_API=groq \
FOUNDERLAB_MODEL=openai/gpt-oss-20b python3 app.py
```

The adapter sends approved synthetic input to the fixed Groq API endpoint using [JSON output](https://console.groq.com/docs/structured-outputs) and validates its responses locally. Requests can be rate-limited, retried once at the same provider for short transient delays, or fail. No provider or paid model fallback. Review Groq's [data controls](https://console.groq.com/docs/your-data); use the local route for authorized real interviews. No Groq credentials are bundled; automated transport tests do not prove availability, price, quality or latency for a real hosted account. No production multi-tenant hosted deployment is claimed.

## Replay the technical cases

```sh
python3 scripts/v03-live-smoke.py --output /tmp/founderlab-live.json
```

Use tests to count source processing, valid exact quotes, uncited material and errors. The report does not measure human time. A separate participant experiment measures time from opening the materials to checking and exporting a decision, including retries and corrections. If a model does not run or takes too long, record that failure; do not substitute the offline sample.

## Optional single-reviewer container

The Dockerfile packages the app and optional preview entry point, not an inference server or model weights. To try the synthetic sample in a disposable container, run `docker build -t founderlab-review .` and `docker run --rm -p 127.0.0.1:8765:8765 founderlab-review`. Keep it on loopback. For live inference, the model endpoint must be reachable from that container; prefer the direct localhost instructions above for first-run verification. This container recipe is not a production deployment, multi-tenant session sharing, a credential broker, or independently verified Docker Desktop support. Don't put an unauthenticated shared SQLite workspace on the public Internet.

### Optional isolated browser preview (not deployed)

The separate `hosted_trial.py` entry point is **off by default**. It issues a random HttpOnly, SameSite cookie (Secure by default), starts a separate temporary SQLite file per browser session, rejects analysis unless inputs are explicitly labeled synthetic, expires inactive sessions after 20 minutes, and limits inference to one concurrent run and three analyzes per network peer per five minutes. A test checks that an unrelated browser cannot load another browser's saved review. The application ignores untrusted forwarded client-IP headers; behind a shared proxy the application limit may apply jointly. Apply a per-client rate limit at your trusted edge if deploying this. Data and cookies are for disposable fictional testing, not customer interviews.

For a loopback-only HTTP check:

```sh
FOUNDERLAB_ENABLE_HOSTED_TRIAL=1 python3 hosted_trial.py --local-http
```

For a deployment candidate, omit `--local-http`, serve through an HTTPS reverse proxy, allocate enough requests/time for the multi-stage model, configure only a no-charge provider, and test in two clean browser sessions. Docker command override: `python3 hosted_trial.py --host 0.0.0.0 --port 8765`, with `FOUNDERLAB_ENABLE_HOSTED_TRIAL=1` supplied at runtime. No claims are made about working credentials, multi-replica state, proxy integration, or production security. Never publish account data, raw customer notes, or an inference key.
