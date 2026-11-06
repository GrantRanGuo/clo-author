# Review Skill -- Gotchas

Known failure points and edge cases for paper/code/strategy review.

- Editor's desk review may desk-reject incomplete drafts -- specify submission stage explicitly if the paper is early-stage.
- Comprehensive causal and theory audits finish all applicable phases after a critical finding. Quick triage may stop only within its explicit scope; dependent checks stay pending, not N/A.
- Peer review dispositions are assigned by the editor, not random -- user can influence by specifying journal culture in the request.
- `framework/rules/quality.md` defines the role of advisory talk scores. Factual and compilation failures remain explicit findings.
- Blind review excludes prior verdicts and creator judgments. Remediation includes prior reports and is labeled accordingly; inherited production context cannot be described as blind.
- Code review checks both the script AND its output. A script that runs clean but produces wrong numbers still fails.
- Writer-critic deductions from `working-paper-format.md` are required (blocking), not advisory. Missing `\doublespacing` is -5, not a suggestion.
- Voice fidelity uses a populated guide. Missing optional calibration is justified N/A; missing calibration explicitly required by the user is pending. Other manuscript checks continue.
- The strategist-critic uses severity classification (CRITICAL/MAJOR/MINOR), not a point-deduction rubric. The coder-critic and writer-critic use point deductions.
- Theorist-critic should not lecture authors on their own methods. Check `framework/references/domain-profile.md` for the paper's authors before flagging textbook issues.
- Critics may verify sources, investigate alternatives, and recompute in isolated temporary paths; they do not select replacement project data or edit production artifacts.
- R&R reuses prior dispositions where available. Use the journal/requested round policy and report actual unresolved issues; do not invent an automatic three-round rejection.
- The editor is NOT a third referee -- they synthesize and decide, not add new substantive criticisms.
- When reviewing structural papers, don't penalize for missing parallel trends. When reviewing descriptive papers, don't penalize for missing identification. Paper-type awareness is mandatory for all critics.
- Standalone code review uses categories 5-16; add 1-4 when research alignment is requested. Run language-specific checks, not unconditional R conventions.
