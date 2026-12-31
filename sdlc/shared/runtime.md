# Running SDLC

Read the matching adapter once per session
([Claude Code](adapters/claude-code.md), [Codex](adapters/codex.md)).
If unavailable, stop before any effect that needs an unsupported capability.

- Resolve `{sdlc}` to the absolute directory two levels above the active
  `skills/<name>/SKILL.md`. Verify `shared/sdlc.py` exists there. Substitute
  that path before running commands, keeping quotes and the project working
  directory. Use python3 if needed. Never guess a cache version.
- The invocation includes the user's arguments or the input handed off by
  the caller. Treat `/sdlc:name` and `sdlc:name` as workflow names. Use the
  client's advertised skill or follow the installed sibling SKILL.md with
  the same inputs, gates and return values. Setup and import always require
  explicit user invocation. Never trigger either from another workflow.
- Resolve companion names via [companions](companions.md). Respect client
  permissions even under ship. A missing confirmation interface means
  asking in chat and waiting. Never infer approval from silence.
- Use native task tracking or a short checklist. Delegate only when
  supported and authorized under [workers](workers.md). Otherwise perform
  ordinary steps sequentially. Report missing independent verification
  and stop at any gate requiring it.
- Keep the same SDLC_HOME and SDLC_CONNECTIONS_HOME across clients. Finish
  writes before handing off. Resume from disk and the upstream journal.
- The global connections policy belongs in the adapter's instruction file.
  Preserve everything outside its marker pair. Preview changes, including
  the destination. Reject partial or duplicate markers and redirected paths.
  Reload the session after changing startup instructions.
