---
paths:
  - "quality_reports/referee*"
  - "quality_reports/reviews/**"
---

# Revision Protocol — R&R Cycle

Identify the requested work before routing comments. Classification alone returns the requested list or tracker. Drafting a response permits proposed language. Only an implementation request or approved plan covering the work authorizes changes to the paper, code or analysis.

## Comment Classification

| Classification | What It Means | Routed To |
|---------------|---------------|-----------|
| **NEW ANALYSIS** | Requires new estimation or data work | Coder → coder-critic |
| **CLARIFICATION** | Explain an existing point more clearly | Writer → writer-critic |
| **REWRITE** | Restructure the argument or sections | Writer → writer-critic |
| **DISAGREE** | Diplomatic pushback needed | Flagged for User review |
| **MINOR** | Typos, formatting | Writer |

## Using the classification

- Separate mixed requests into traceable subcomments. The routes above describe who would carry out authorized work.
- For implementation, use the dependencies and independent checks in `framework/rules/permissions.md` for the affected artifacts. Flag consequential new design choices and all disagreements for the PI.
- In any requested letter, distinguish proposed work and unresolved disagreements from completed changes. Give locations and evidence for completed work.
- The Orchestrator tracks which comments are resolved and which are pending
