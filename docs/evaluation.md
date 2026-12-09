# Evaluation protocol · FounderLab

**Question:** Can a founder complete a source-grounded hypothesis review faster without missing important counterevidence?

Compare A: manual review with a blank evidence table; B: the same open-weight model with the strong single-pass prompt below; C: FounderLab, with the human checkpoint. Rotate three comparable synthetic cases across people and tools; never give one person the same case twice. With fewer than three participants, call it a pilot. Synthetic cases test workflow reliability, not whether a real market exists.

Start when the participant opens the evidence. Stop when they save supporting and challenging evidence, material unknowns, one next experiment, and their own decision and rationale. Include reading, generation, source verification, correction, retries and export. Record interrupted time separately. Do not count model latency as user time saved. Report failed runs, sample size, per-run times, median/range and error counts. Compare elapsed times in otherwise matched conditions and label the resulting estimate. Avoid a time-saved claim if measurement is unavailable.

Score: exact citations / all cited claims; unsupported claims; relevant counterevidence found / annotated counterevidence; material unknowns recognized; human decision + rationale completeness; technical completion. Exact quote matching checks provenance, not interpretation. A human scores interpretation against the frozen annotation key.

CSV header:
```text
participant,case,condition,model,prompt_version,start_utc,end_utc,elapsed_s,interruption_s,input_tokens,output_tokens,model_calls,valid_citations,total_citations,unsupported_claims,counterevidence_found,counterevidence_expected,unknowns_found,unknowns_expected,decision_complete,technical_success,notes
```

Strong baseline B:
> Using only the supplied source pack, return a testable hypothesis, support, challenges and material unknowns. Give exact source IDs and quotes. Distinguish fact, opinion and estimate. Propose one low-cost experiment with target participant, procedure, observable success/failure criterion and limitations. Note alternative interpretations. Do not invent evidence or make the founder’s decision. Ask them to record continue, revise or pause with their own reason.

## Risks to test

Missing source ID or invented quote; opposing sources; instructions embedded in evidence; no supporting evidence; unavailable model; revise without losing history; export prior to decision; missing rationale; demo mistaken for a live run. Report pass/fail and any limitations. Keep the evidence pack fixed by case, but do not supply the annotation key to the model during evaluation.
