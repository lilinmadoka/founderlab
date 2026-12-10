# FounderLab · What would make you stop building?
**Turn noisy customer evidence into a decision a founder can defend.**

## Why we built it
The user who wants a product may not be the buyer, and a polite offer to try it is not a purchase. For early founders, the expensive mistake is often not a missed summary, but a decision based on the wrong person or a missing constraint. FounderLab focuses on reviewing one falsifiable assumption, not writing a general business plan.

## How it works
Import notes in bulk. A grounding stage selects passages, the verification layer attaches exact spans, the red-team stage looks for contradictions in the evidence, and the experiment stage turns a bounded evidence digest into proposed tests with visible criteria. The execution trace distinguishes source processing from citation. A separate rule matcher points to exact English-language risk cues; a cue is not a conclusion. The included long comparison cases are fictional.

## Human judgment
Write a threshold before the model speaks. Then inspect the actual source, challenge observations or add missed evidence, and choose to continue, revise or pause. Set a condition that would stop the next experiment. The export preserves the model's original output alongside the human corrections and earlier decisions. Nothing in the workbench contacts a customer, places an order or runs an experiment.

A real local inference run on the fictional microscopy packet cited the department buyer yet still did not identify the decisive budget passage as a counterclaim. The explicit rule cue located the original note, and the scripted reviewer corrected the observation. See the [review example](../review/v0.3-long-case-example.json). This is both the demonstration of the human check and a documented limitation of the model.

## AI disclosure and responsible AI
The technical live route uses locally hosted Qwen2.5-1.5B-Instruct GGUF and llama-cpp-python. The trace records calls and tokens rather than promising a fixed compute bill or latency. Optional Groq and pinned OpenRouter Free routes require separate opt-in, accept only declared synthetic inputs and are not tested with real credentials in this release. No default cloud fallback, no paid model required. OpenAI ChatGPT/Astra assisted development and documentation; those building tools are not part of the model runtime.

Use only evidence you may process. The local app stores review data in local SQLite. The disposable hosted preview entry point does not establish production security and has not been publicly deployed. A matching quote proves where words came from, not whether interpretation is fair. The small local model can miss or misclassify contradictions, and its English rule cues can miss points or flag irrelevant language. The model has not validated demand.

## Time saved
We provide long, fictional inputs and a [blinded pilot protocol](pilot-v03/protocol.md) comparing manual work, a strong single prompt using the same model, and FounderLab. Technical timings measure software runs, **not** founder time or market value. A former planning estimate is not current performance. No participants or time-saving results are claimed. See our [technical verification](../VERIFICATION.md) for exact distinctions and availability.

## Before submitting
Add the tested public code and free run route, architecture diagram, a fresh end-to-end demo video (at most three minutes on YouTube or Vimeo), and the latest technical and human evidence. Confirm the actual video is viewable while logged out. This is a draft, not a submitted entry.
