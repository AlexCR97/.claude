# Review rules

The rules `/sdlc:code-review` checks code against: where they live, how one is written, which one wins, what counts as a finding, and how a rule is added or turned off. Terms mean what [`GLOSSARY.md`](../GLOSSARY.md) says; the decisions are in [ADR 0027](../docs/adr/0027-code-review-applies-layered-rules.md).

## Where rules live

| Level         | Folder                                                              | Applies to                          |
| ------------- | ------------------------------------------------------------------- | ----------------------------------- |
| **Plugin**    | The skill's own [`guidelines/`](../skills/code-review/guidelines/)   | Every review                        |
| **Directory** | `.sdlc/code-review/guidelines/` at the root of the directory        | Every reviewed file in it           |
| **Module**    | The same folder in any subdirectory, such as `src/billing/`         | The files beneath that subdirectory |

In git, the directory's root is the git root. Outside git it is the highest folder above the reviewed files, below the home folder, that holds `.sdlc/code-review/`, else the working directory. The SDLC home (`~/.sdlc`) is never read as rules.

```
.sdlc/code-review/guidelines/
├── general/          a topic: applies to every file
│   ├── high.md       one file per severity: critical.md, high.md, medium.md, low.md
│   └── off.md        the rules of this topic turned off here
└── csharp/           a topic named after a language: applies to its files only
    └── medium.md
```

## A rule

A `##` section of a severity's file:

```markdown
## TenantInQuery: Every query names its tenant

A query with no tenant filter returns other customers' rows, and nothing fails when it does.

**Fix**: start from `ForTenant(tenantId)`, or filter on `TenantId` in the query itself.
```

- **The code** is unique within its topic, across its severity files: PascalCase words that name the defect, never a number. In a report and a comment it is written `{topic}/{Code}`.
- **The title** says what must hold. **The text** says what goes wrong otherwise and which cases are exempt, then the fix. It must be checkable by reading code, and not something a formatter or linter already enforces.
- **Every `##` heading in the file is a rule.** Text above the first one is for people: no reviewer sees it.

## Which rule wins

- **The nearest level wins** on a match of topic and code, its severity included: module, then outer module, then directory, then plugin. The same code in another severity file of a nearer level therefore grades the rule again there.
- **`off.md` turns rules off** for the files its level covers, one `- {Code}: {reason}` item each. An entry with no reason is not applied. A nearer level turns the rule on again by defining it.
- **Documented standards count too**: what `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, `CODING_STANDARDS.md` and `.editorconfig` say about code applies from the folder each sits in, and `.claude/CLAUDE.md` and `.github/CONTRIBUTING.md` from the folder that holds the `.claude` or `.github`. At one level the rule files come first and the standards next, and both come before every farther level: a directory's `CLAUDE.md` beats a plugin rule, and loses to the directory's own rule files. A developer's personal files, `~/.claude/CLAUDE.md` and the rules beside it, are no level.

## What `review rules` reports

`review rules [--at <commit>] <path>...` prints JSON, the same on every run. It lists the rules of every severity, since context may raise a finding above its rule's. `--at` reads the directory's and modules' rules and standards from a commit; the plugin's always come from the plugin.

| Key                          | Holds                                                                                                                                                                                                              |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `root`, `root_found_by`      | The directory's root, and whether `git`, a `rules folder` or the `working directory` gave it                                                                                                                       |
| `at`                         | With `--at`: the `commit`, and in `differs` every rule file and standard that is not the same in the working tree                                                                                                  |
| `groups`                     | The files the same rules apply to, the IDs of those rules, those that are `off`, and `precedence`: the rule folders and standards in their order, `place` 1 winning                                                |
| `rules`                      | Each rule once, with its full text                                                                                                                                                                                 |
| `overrides`, `off`, `skipped` | Rules that replaced farther ones; rules turned off, with the reason; what a rules folder holds that was not applied, with why, a code fence that never closes included                                            |
| `languages_without_topic`    | Languages under review that have no topic of their own                                                                                                                                                             |

A standard is only listed: whoever reviews opens it, with `git show {commit}:{path}` under `--at`, since the working tree's copy is not the one that applies.

- **A path that does not exist is an error**, so files the change deletes are left out of the call. Under `--at`, one that only the commit has is accepted, and gets the rules that cover it there.
- **Files of several repositories are an error**: one run per repository.
- **Outside git, a folder stands for everything in it but dot folders.** Name the source folders where it also holds dependencies or build output.

## Findings

A finding names one defect, its place, its severity and its fix.

- **A finding of a rule** quotes the code that breaks it and cites `{topic}/{Code}`. One of a documented standard cites the file and the heading or setting instead.
- **A bug** gives a concrete input or state, and the path from it to the wrong result, step by step as `file:line`. One whose path has a step nobody could confirm is a **suspected** bug, and says what would confirm it.
- **A defect a rule covers is that rule's finding, however it was found.** It takes the rule's code and severity, and there is no finding when the rule is off.
- **A rule of `smells` is a judgement call**, and its finding says so.
- **A rule's severity is a floor.** Context may raise a finding above it, with the reason stated, and never lowers it.

A finding no rule covers, a bug or a breach of a documented standard, is graded by what it does:

| Severity     | When                                                                                                                         |
| ------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| **Critical** | Data is lost, corrupted or shown to someone who may not see it, or someone gains access they should not have                 |
| **High**     | Ordinary use gives a wrong result, a crash, a hang or an outage, or breaks something that depends on this code               |
| **Medium**   | The same, but only in unusual conditions; or a cost that grows, such as slowness or an error nobody can trace                |
| **Low**      | It works, and is harder to read or change than it needs to be                                                                |

A suspected bug keeps the grade it would have if it were real.

## Adding a rule or turning one off

Each change is one file edit in the user's directory, shown first and written after a yes.

1. **Level.** The directory's root for a rule that holds everywhere in it, or the subdirectory the user means by "this module"; ask when two fit. After a review of a pull request, this is the user's own copy of the repository. The plugin's `guidelines/` is never the place: an update replaces it. Neither is the home folder itself, whose `.sdlc` is the SDLC home.
2. **Topic, severity and code**, for a new rule. A topic is an existing one that fits, or a new name. A rule for one language goes under the spelling `review rules` gives that language in `groups`, as `csharp`: any other spelling becomes a topic for every file. Grade it by the table above. Then look for `## {Code}:` in that topic at every level, the plugin's and modules' included: a match would replace a rule or be replaced by one, so take another code unless that is the point, and then name the rule it replaces.
3. **The entry**, for a rule turned off: `- {Code}: {reason}` in `{topic}/off.md`, at the nearest level that covers where the rule is wrong and no more. The reason is the user's; ask when they gave none. A rule that this same level defines is edited or deleted instead.
4. **Ask the guard**, in a git repository: `guard check --op edit --repo <directory>`. Refused: show the text and where it goes, and write nothing.
5. **Show** the file's path and the exact text, and wait for an explicit yes. Then write it, uncommitted.
6. **Check it** with `review rules` on a file it should reach: the rule is listed at its level, or under `off`, and `skipped` names nothing new. Say so when git ignores the file, since the rule then stays on this machine, and that pull requests follow it once it is on their target branch.
