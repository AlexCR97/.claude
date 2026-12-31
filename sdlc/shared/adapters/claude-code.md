# Claude Code

Use the Skill tool with the advertised plugin-qualified name. AskUserQuestion
handles discrete choices. Use the Agent tool only when authorized.

Check `~/.claude/CLAUDE.md` for the live checkout's
`@instructions/rules/connections.md` import. If present, check the marked
block in `~/.claude/instructions/rules/connections.md` and use that file for
approved updates. Never create a second copy under `~/.claude/rules/`.
Otherwise use `~/.claude/rules/connections.md`. If both rules are active,
report the duplicate and stop. Create a missing rule only at the selected
destination. Stop on an unmarked existing file and preserve all text outside
the marked block.

For ship waits use PushNotification when available and authorized. If deferred, use ToolSearch with `select:PushNotification`. Otherwise explain in chat and wait.

For optional connection notes, resolve `{agent-home}` to ~/.claude.
