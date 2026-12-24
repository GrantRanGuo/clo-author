# Revise

Use the referee reports, requested deliverable and any supplied paper or plan. Consult the configured manuscript and relevant scripts or logs as needed to distinguish existing work from new requests.

## Classify comments

Use the five classes and routing in `framework/rules/revision.md`. Give each comment an ID, a classification, a proposed action and any unresolved decision. Preserve the original numbering and split compound comments when their actions differ.

**Classification only** ends with the requested list or tracker. Do not dispatch implementation, edit the manuscript or code, run new analyses or draft a letter. For a requested tracker use `templates/response-tracker.md` at `quality_reports/referee_response_tracker.md` unless another destination is specified.

## Draft a response

For a response request, address each comment in the user's voice. Use `templates/response-letter.tex` for a LaTeX letter at `quality_reports/referee_response_[journal]_[date].tex`. Match quotes to the reports. Cite exact locations and verified results for completed changes. Label proposals, missing evidence and unanswered points. Drafting alone leaves the paper and analysis unchanged.

For DISAGREE, acknowledge the concern, explain the evidence and offer a partial concession where warranted. Use `templates/diplomatic-disagreement.md` and flag the position for PI review.

## Implement authorized revisions

Route only the changes the request or approved plan covers. Preserve the submission baseline and use the actual manuscript files from `project-layout.json`. Ask about consequential missing choices and continue independent work. Verify changes and affected dependencies through the relevant critics before reporting resolution. Update any requested tracker or response from the work actually performed. See `gotchas.md`.
