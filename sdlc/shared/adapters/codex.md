# Codex

Use the skill name as listed by Codex or follow its installed instructions.
Use structured input when available, otherwise ask in chat. Use native
subagents only with authorization. Honor sandbox and approval boundaries.

The global connections rule is a marked section of `AGENTS.md` in CODEX_HOME
(default `~/.codex`). If AGENTS.override.md takes precedence, report it
and stop. Create a missing file, append an absent block with approval, or
replace only the marked section. Preserve all other text.

For ship waits use an authorized in-session notification if available, otherwise ask directly in chat. Always wait for the user at the same gate.

For optional connection notes, resolve `{agent-home}` to CODEX_HOME (default ~/.codex).
