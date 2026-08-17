# Drafting Gates -- Approval Checkpoints

Draft sections in this order, pausing for user approval at each gate.

---

## GATE 1: Introduction + Literature Positioning

Present to user. Wait for approval before proceeding.

User may redirect:
- Framing
- Contribution positioning
- Literature emphasis

---

## GATE 2: Data + Empirical Strategy (or Model, for structural papers)

Present to user. Wait for approval.

User may adjust:
- Sample restrictions
- Variable definitions
- Specification details

---

## GATE 3: Results + Robustness + Conclusion

**Hard prerequisite:** Requires actual output files (see Artifact Prerequisites in the agent).
- At least one table and one figure must be **promoted** (`python3 scripts/promote.py list`); files in `manuscript/tables|figures/` without a ledger row do not count (INV-23)
- Numbers may be cited only from promoted files, never from `explorations/` directly

Present to user. Wait for approval.

---

## Application Rules

- **Single-section drafts:** The gate for that section applies.
- **Full drafts (`/write full`):** All three gates apply in sequence.
- **BLOCKED items:** Results/Conclusion cannot be drafted without output files.
- **VERIFY items:** Citations that need user confirmation.
- **VOICE items:** Style guide not yet extracted (drafting blocked until resolved).
