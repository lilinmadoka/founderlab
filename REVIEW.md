# FounderLab v0.3 · Independent review handoff

**Goal:** Compete for the HETIC 2026 grand prize with a credible, reproducible entry. Treat these materials as claims to verify, not as evidence that the project will win. This repository is the review package, not a final competition submission.

## Competition context

[AI Agents for Founders Challenge — HETIC 2026](https://ai-agents-founders-hetic-26.devpost.com/) asks teams to save founders time on one concrete entrepreneurial task while retaining meaningful human judgment. The [official rules](https://ai-agents-founders-hetic-26.devpost.com/rules) require teams of 2–4 eligible higher-education students and work created during the submission period. The written cutoff (Dec 18 at 17:00 CET; Dec 19 at 00:00 UTC+8) is earlier than the [platform schedule](https://ai-agents-founders-hetic-26.devpost.com/details/dates) (Dec 18 at 23:00 CET); plan to the earlier time.

| Rubric | Weight |
|---|---:|
| Business value and time saved | 25% |
| Human judgment by design | 20% |
| Agent design and reliability | 20% |
| Frugality and accessibility | 15% |
| User experience | 10% |
| Documentation and responsible AI | 10% |

For submission: English project page, complete demo of at most 3 minutes on YouTube/Vimeo, a no-cost way to test the agent, public source or exported workflow with setup instructions, architecture diagram, full model/tool disclosure, time-saved report, and human-judgment and responsible-AI sections. Runtime must use free-access or open-weight models; development AI assistance must be disclosed separately. The original MP4 here is a review artifact, not a replacement for the required external video link.

## The product claim to challenge

FounderLab helps review **one falsifiable business hypothesis**. The model proposes evidence-linked observations and next tests; the code verifies source IDs and exact quotes, not whether those quotes justify the interpretation. The founder makes the decision, cites sources, can record a correction and sets a stopping condition. The export keeps the original output and the human decision side by side. There is no outreach, autonomous decision, or public deployment of the Python server.

The fictional microscopy case illustrates why: student interest does not prove that a university has a budget or will buy. In recorded v0.1 live inference, the small local model missed a procurement note, and the scripted reviewer corrected the decision. The omission is a known limitation, not a win for model recall. v0.3 adds a three-stage trace, source-linked risk cues, bulk transcripts, multiple human corrections and a follow-up history. It does not guarantee semantic counterevidence recall.

## Where to start

| Material | Location |
|---|---|
| Run the complete local app, including real free inference | [README](README.md) |
| Open in a browser with no install; fictional sample and simulated model loss only | [Download current offline trial](review/FounderLab-v0.3-Trial.html) |
| Exact v0.2 trial ZIP sent to the team | [Archived v0.2 trial bundle](review/FounderLab-v0.2-trial-bundle.zip) |
| Architecture | [Diagram](docs/architecture.svg) |
| Tests and observations versus claims | [Verification](VERIFICATION.md), [v0.3 review notes](docs/v03-review-notes.md) |
| Cases, timing protocol and blank records | [Evaluation](docs/evaluation.md), [long-case pilot plan and cases](docs/pilot-v03/), [worksheet](docs/trial/worksheet.md) |
| An inspectable test export, not real customer evidence | [v0.3 local inference and scripted correction](review/v0.3-long-case-example.json) |
| Competition copy and time estimate | [English draft](docs/devpost-draft.md), [time-saved report](docs/time-saved-report.md) |
| Existing recording, before v0.2 | [77-second v0.1 demo](media/FounderLab-v0.1-demo.mp4) |

## What is verified, and what is missing

- At v0.3, automated unit and HTTP tests and Chromium checks cover the workbench and isolated preview. See VERIFICATION.md for full technical checks and real local inference results. A no-model trial must not be confused with actual inference.
- Measured model latency and passing tests are not human time saved. The 180-to-165-second comparison is an illustrative estimate, not a user result. No participant benchmark or real customer demand is claimed.
- Independent Mac cold-start and held-out semantic quality still need testing. Previous successful structural validation did not stop the smaller model from overlooking important counterevidence.
- Before a final submission, produce an updated v0.3 demo, confirm its unlisted YouTube/Vimeo link from a logged-out browser, and replace estimates with observed pilot results if available. No formal submission has been made.

## Suggested prompt to copy to a reviewer

> Review this repository as a skeptical HETIC judge and first-time user. Read REVIEW.md, try the offline workflow, and test real free-model inference only if you can set it up. Separate confirmed defects, product risks, and missing evidence. Cite file paths/lines and give explicit acceptance checks for each defect. Evaluate time and missed counterevidence against manual review and a strong same-model prompt; do not treat the synthetic example, automated test count, or estimated time saved as human evidence. Give the top three fixes ranked by rubric impact and effort. Do not edit the repository or publish anything.
