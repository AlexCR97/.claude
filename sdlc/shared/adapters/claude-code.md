# Claude Code

Use the Skill tool with the advertised plugin-qualified name. AskUserQuestion
handles discrete choices. Use the Agent tool only when authorized.
The global connections rule is `~/.claude/rules/connections.md`. Create
it if absent or replace the marked rule. Stop on an unmarked existing file.

For ship waits use PushNotification when available and authorized. If deferred, use ToolSearch with `select:PushNotification`. Otherwise explain in chat and wait.

For optional connection notes, resolve `{agent-home}` to ~/.claude.
