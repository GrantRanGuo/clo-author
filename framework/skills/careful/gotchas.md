# Careful: operational notes

- `git push --force-with-lease` is included in force-push checks.
- Plain single-file `rm` is not blocked by careful alone; protected paths and freeze are checked independently.
- User terminals, opaque scripts, interactive input, and tools without hook coverage are outside these command checks.
- Guard status requires the exact hook session ID. Existing project-wide guard state is not reused.
