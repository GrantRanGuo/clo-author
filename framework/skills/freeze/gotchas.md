# Freeze: operational notes

- Workflow commands run from the project root; the CLI resolves relative paths from its current working directory.
- Use the exact identity supplied by the hook. Codex subagent hooks can share their parent's hook session ID.
- Guard expiry is 24 hours after activation, even when the host delays SessionEnd.
- Recognized shell writes are checked; arbitrary program behavior still depends on native permissions.
- `freeze off` disables only freeze. Protected research paths remain protected.
