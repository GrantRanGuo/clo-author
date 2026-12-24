# Add a shared skill

Put the workflow in `framework/skills/<name>/workflow.md` and its metadata in `framework/manifest.json`. The renderer builds both native views. Keep generated files under `.claude/skills/` and `.agents/skills/` untouched.

This example lists existing exploration outputs in chat. It needs no script execution, write access or research role. Use a disposable project to try it.

## 1. Register the skill

Add this object to the `skills` array in `framework/manifest.json`. Choose a unique name and describe when to use the skill and what it returns.

```json
{
  "name": "result-inventory",
  "description": "List existing files for one exploration when the user asks what outputs are available. Report paths in chat.",
  "claude_metadata": {
    "argument-hint": "<slug>",
    "allowed-tools": "Read,Glob"
  }
}
```

## 2. Supply the workflow

Save the following body in `framework/skills/result-inventory/workflow.md`. The renderer supplies the header and translates named commands for Codex.

```markdown
# Result inventory

Use `/result-inventory <slug>` to list files for a single exploration.

1. Resolve the requested slug to one existing exploration directly under `explorations/`. If the request is ambiguous, ask which exploration. Reject traversal and skip symbolic links.
2. List regular files under `explorations/<slug>/output/`. Keep the paths relative to the project root. Report missing, inaccessible or partially inspected directories separately from an empty directory.
3. Return the paths and coverage in chat. Keep the task read-only. File presence alone establishes neither validation nor permission to promote.
```

## 3. Choose invocation and distribution

This example permits ordinary discovery. For a workflow that requires explicit invocation, add `"disable-model-invocation": true` inside `claude_metadata`. The renderer also sets `allow_implicit_invocation: false` in the Codex policy. Check this setting against the intended trigger. Keep permissions narrow. Host controls and `framework/CONTRACT.md` govern what an invocation can authorize.

For a reusable release, also list `framework/skills/result-inventory/workflow.md` and each supporting file in the `managed` array of `framework/distribution.json`. A local experiment needs no release change. Load supporting resources only when needed.

## 4. Render and check

From the project root, run `python3 scripts/sync_adapters.py --check` to preview drift. Review any existing customization before running `python3 scripts/sync_adapters.py --write`. Run the check again and inspect both generated headers and the invocation policy.

Try `/result-inventory loan-review` in Claude or `$result-inventory loan-review` in Codex. With a fixture at `explorations/loan-review/output/tables/summary.tex`, expect that path in chat. A sibling exploration must stay outside the listing. Try an empty directory, a missing directory and an ambiguous request. Verify that no file changes or promotion occurred. Record which hosts were actually exercised. Rendering a header alone cannot verify live discovery.
