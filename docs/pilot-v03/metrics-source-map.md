# Evidence required before filling a result
|Possible claim|Required evidence|Not a substitute|
|---|---|---|
|Three long synthetic cases|cases.json, counts of whitespace-separated words in evidence texts, 7 unique IDs per case; regenerate with build_cases.py|Human validation|
|Local inference actually executed|Raw sanitized request/response metadata, exact model digest/config/commit, stage status, duration and fallback identity|A replay or browser fixture|
|Critical evidence surfaced|Final output, exact source quote/ID and scoped verdict, keyed by case|Stage logs or “7 sources processed”|
|Human time / quality|Run-level rows, frozen rubric, independent scores, failure log, assignment and aggregation described in protocol.md|Model wall time, synthetic characters' timings, prototype or estimated savings|
|Customer demand or business impact|New consented customer or buyer evidence relevant to that claim|Any fictional classroom, till or agency document in this directory|

Suggested anonymous row fields: participant_id, row, period, case_id, arm, commit, model_digest, started_at, handed_in_at, end_to_end_s, cap_s, complete, failure_stage, retry_count, fallback, edits, raw_output_id, final_output_id, blinded_id, assessor1_scores, assessor2_scores, adjudicated_scores. Keep raw human records outside the public repo unless explicit consent covers publication.
