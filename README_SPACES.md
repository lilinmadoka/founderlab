# Optional Hugging Face Spaces preview (synthetic data only)

This is a setup recipe, not a deployed preview or a measured live benchmark. Use the
offline walkthrough if a judge only wants to try the workflow. The main `app.py`
entry point is for **one local user**; never publish it as a shared Space.

### Prepare a Docker Space

1. In a separate **Docker Space** repository, choose free CPU hardware and ephemeral storage. Copy `app.py`, `agent_pipeline.py`, `model_transport.py`, `risk_cues.py`, `hosted_trial.py`, and `index.html` from this review branch. Do not copy credentials, databases, or real interviews.
2. Add the following front matter **at the start of the Space's own** `README.md` (not this guide or the competition repository's README):

   ```yaml
   ---
   title: FounderLab Synthetic Preview
   emoji: 🔎
   colorFrom: blue
   colorTo: indigo
   sdk: docker
   app_port: 7860
   ---
   ```

3. Use this **Space-specific** `Dockerfile`. Unlike the local Dockerfile, it starts only the isolated preview and fails closed unless the enable flag is set.

   ```dockerfile
   FROM python:3.12-slim
   WORKDIR /app
   COPY app.py agent_pipeline.py model_transport.py risk_cues.py hosted_trial.py index.html ./
   ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
   USER 1000:1000
   EXPOSE 7860
   CMD ["python3", "hosted_trial.py", "--host", "0.0.0.0", "--port", "7860"]
   ```

4. In **Settings → Variables and secrets**, add variable `FOUNDERLAB_ENABLE_HOSTED_TRIAL=1`. That's enough for **Synthetic walkthrough**, which never calls a model. No model server is installed in this container. To enable genuine inference, first verify a no-charge project/model and its quota. For the optional Groq route set variables `FOUNDERLAB_MODEL_API=groq`, `FOUNDERLAB_ALLOW_REMOTE=1`, and `FOUNDERLAB_MODEL` to the model ID supported by that project; set **secret** `GROQ_API_KEY` only in Settings. Do not enable paid billing or paste secrets into Git, issue comments, logs, or the browser UI. See [runtime configuration](docs/v03-runtime.md). Setting a variable does not prove that a live request will succeed.
5. After build, open the app's **direct HTTPS address in a new tab**, not the embedded frame (the app intentionally blocks framing). In two independent browser profiles, run a synthetic walkthrough in each and confirm histories stay separate. Before advertising live inference, run a marked-synthetic pilot packet, inspect its trace, and verify it uses the selected provider. If it fails, report failure; the walkthrough is not a substitute model result.

Configuration references: [Hugging Face Docker Spaces](https://huggingface.co/docs/hub/spaces-sdks-docker) and [Space README YAML fields](https://huggingface.co/docs/hub/spaces-config-reference).

### What the shared limits mean

- Six admitted **live reviews per session** and thirty across the process per rolling five minutes. A fresh session does not reset the shared pool. One review can make several model calls; these are not token quotas or provider billing limits. A failed provider attempt still counts as an admitted live review.
- Concurrent **live reviews** default to one for a local provider or three for an enabled remote preset. Set `FOUNDERLAB_MAX_CONCURRENT` (1–16) to a lower limit when required by provider capacity. When a slot is busy the request returns 429 without consuming a review, and there is no waiting queue.
- Static walkthroughs need neither inference quota nor a model slot. Rejected request bodies do not consume inference quota. Cookies isolate temporary per-session history; there is no IP-based inference quota shared by everyone behind the same proxy.
- State and limits are in a **single running process**. A restart discards session history and resets limits. Idle sessions expire after about 20 minutes on the next request; at most 48 sessions are held. This is a small, disposable trial with bounded inference, not a production or abuse-resistant multi-user service. Don't use multiple replicas, mount permanent state, rely on cookie identity as authentication, or remove the secure-cookie requirement. A written “synthetic” declaration isn't a content detector: never enter private or proprietary text. No live Hugging Face or Groq deployment is claimed by these instructions.
