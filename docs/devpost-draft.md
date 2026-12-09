# FounderLab
**Challenge a business hypothesis before committing to it.**

## Inspiration
A polished market report can make weak evidence look convincing. We focused on a founder task that comes before committing resources: review the evidence for one assumption, identify what contradicts it, and choose the smallest useful test.

## What it does
Enter a falsifiable business hypothesis and paste your source excerpts. FounderLab organizes supporting evidence, counterevidence and unknowns, then proposes experiments ranked by a transparent heuristic. Evidence links back to the cited excerpt. The example asks whether a university would buy a microscopy training product this academic year. Students might want the product while procurement has already committed its budget. The two observations answer different questions.

## Human judgment
The founder decides whether to continue, revise or pause, and writes the rationale before exporting a decision brief. The model cannot make the decision, contact customers or take actions on the founder’s behalf. Earlier decisions remain inspectable. The validator can check that a quotation exists in the original excerpt; only the reviewer can judge if the interpretation is justified.

## AI disclosure
- Model inference is optional for the prewritten sample and runs locally for a live analysis. The sample is clearly marked and is not a recorded model run.
- The live model tested was Qwen2.5-1.5B-Instruct GGUF through local llama-cpp-python 0.3.38; the sample browser run made one inference call (416 input and 268 output tokens). The live model proposes evidence classifications, questions and candidate experiments. Program logic checks citation integrity, ranks candidates and records decisions. No paid model or inference service is required at runtime.
- Development assistance: OpenAI ChatGPT / Astra assisted with drafting, coding, and test planning. Those systems are not called by the running app.
- See the run instructions for the model, runtime, and setup, and the technical evaluation for observed calls and token consumption.

## Responsible AI
Supplied excerpts and decision records remain in the local system when using a local runtime. Do not provide records you are not authorized to process. The example sources are fictional. Misclassification, context loss and fabricated or irrelevant quotations are possible. FounderLab neither verifies real-world source truth nor establishes demand. The experiment score is a prioritization aid, not a probability, research finding, or a recommendation to proceed.

## Time saved
See the evaluation protocol for the manual, same-model single-pass, and FounderLab conditions. The benchmark must include human review and correction time. Technical timings are not measurements of time saved by founders. Do not claim founder time savings until results are collected or an estimate is clearly labeled with its assumptions.

## Submission review checklist
- Provide a public repository or exported workflow, this English project description, and the architecture diagram.
- Provide a no-cost test route and an end-to-end demo video of at most three minutes, with the model source and actual human checkpoint visible.
- Complete team and eligibility fields, verify permissions for everything published, and inspect the anonymous judge view before submitting.
