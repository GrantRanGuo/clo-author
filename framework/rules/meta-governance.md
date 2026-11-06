---
paths:
  - "framework/**"
  - ".claude/**"
  - ".codex/**"
  - ".agents/**"
---

# Framework Maintenance and Reusable Learning

This repository is both a reusable research framework and a working project. Preserve user customizations in project facts, domain/journal profiles, and native settings while changing the shared defaults.

## Authorized maintenance

A user request or approved maintenance plan can authorize changes to rules, skills, agent prompts, and tests within its stated scope. Do not interpret the learning-promotion policy below as another approval gate for that work. Edit canonical `framework/` sources and regenerate managed adapters with `scripts/sync_adapters.py`; retain tests and independent review appropriate to the change. Research-result prerequisites govern research results, not package infrastructure.

Distinguish reusable improvements from project-specific choices. Keep machine paths and institutional settings in appropriate project-local configuration rather than generic guidance. Keep credentials in the host's secure credential storage, never in committed files, reports, or memory. Reusability does not authorize a Git commit or publication.

## Unrequested learning promotion

Recurring project observations can inform a proposed framework improvement. Claims that a pattern generalizes across projects need actual supporting examples; do not invent validation counts or performance statistics. Draft a concrete change when useful, and obtain the user's authorization before turning incidental observations into durable memory or new shared policy. Existing authorization for that exact maintenance change remains sufficient.

A learning proposal should identify evidence, intended scope, and affected guidance. Promotion of **research results** is a separate operation governed by `CONTRACT.md`, `explorations.md`, and the promotion ledger; only the PI authorizes a specific result. No critic score or automatic learning loop substitutes for that decision.
