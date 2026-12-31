# SDLC

Agentic software development life cycle: intake, plan, implement and document. A ticket is taken in, planned, implemented and recorded so another session can resume it. It works with tickets from GitHub and Azure DevOps and with local ones.

## Language

### Where tickets are kept

**SDLC home**:
The directory every ticket is stored under: `~/.sdlc`, or the directory `SDLC_HOME` names. It holds the root `sdlc.json` and one directory per namespace.
_Avoid_: Tickets home, ticket store, TICKETS_HOME

**Namespace**:
The top level of the SDLC home: one body of work that must never mix with another, such as an employer, a client or personal work. Holds products. Its `namespace.json` holds each source's namespace-level coordinate: an Azure DevOps organization, or a GitHub owner.
_Avoid_: Organization, owner, account

**Product**:
A body of work inside a namespace that tickets are filed under, such as a billing app or a notes app. Holds one directory per source. Its `product.json` holds each source's product-level coordinate: an Azure DevOps project, or a GitHub repository.
_Avoid_: Project, board, space

**Fallback product**:
A namespace's product named `default`, where a ticket is filed when its namespace is known but no product fits it. `default/default`, the fallback product of the namespace named `default`, receives a ticket that no namespace fits either.
_Avoid_: Catch-all, inbox

**Default namespace**:
The namespace a new ticket is filed under when neither the ticket nor the session context decides: the one `sdlc.json` names in `default_namespace`, else the namespace named `default`.

**Default product**:
The product a namespace files a new ticket under when nothing else decides: the one its `namespace.json` names in `default_product`, else its fallback product.

**Session context**:
The namespace, and optionally the product, a conversation chose with `/sdlc:setup`. It decides which ticket a reference means first and where a new ticket is filed.
_Avoid_: Context (on its own), ticket-context

**Source**:
The system a ticket lives in: `github`, `ado` (Azure DevOps) or `local`.
_Avoid_: Provider (that names the files describing a source), tracker, backend

**Provider**:
The files that describe one source: what it can do, its coordinate names and id shape, how a ticket is downloaded from it, and its gotchas.
_Avoid_: Role file, contract, recipe

**Coordinates**:
The values that locate a ticket in its source, named by that source's provider: an organization and a project, an owner and a repository. A ticket's `ticket.json` records its own, and they win over any binding.
_Avoid_: Address, location

**Binding**:
The coordinates a namespace or product records for one source, under `sources.{source}` in its `namespace.json` or `product.json`. New tickets are downloaded with them, and a pasted reference is filed by them.
_Avoid_: Mapping, ticket-setup

**Effective config**:
The `sdlc.json`, `namespace.json` and `product.json` that apply to a ticket, merged, the inner level winning. Every skill reads this, never one file alone.
_Avoid_: Settings, config.json

**Filing**:
Choosing the product a ticket not yet on disk is placed under: first which products can hold it, then which of them the session context, the invocation directory or the default product prefers.
_Avoid_: Routing, moving, ticket-move

**Ticket directory**:
One ticket's directory, at `{namespace}/{product}/{source}/{id}` in the SDLC home: `ticket.json`, `plan.md`, `journal/`, `raw/` and `artifacts/`. Its layout is in `shared/store.md`. A remote ticket's directory is a cache: `fetch` rebuilds all of it but `ticket.json`'s own keys.
_Avoid_: Ticket folder

**Archive**:
A zip of the SDLC home, or of one namespace, product or ticket in it, made to carry that work to another of the developer's machines. It carries a remote ticket as its `ticket.json` alone, since the other machine fetches the rest.
_Avoid_: Backup, snapshot, bundle

**Export**:
Writing an archive from the SDLC home.

**Import**:
Merging an archive into the SDLC home: what is missing is added, what differs is asked about, and nothing is deleted. Never a name for intake.
_Avoid_: Restore, sync

**Delivered**:
Said of a remote ticket whose work is done: final upstream (a GitHub issue closed for any reason, an Azure DevOps work item whose state's category is `Completed` or `Removed`) with no pull request still open, a draft or on an unknown host. Read live, and reported by `sync`. A local ticket is never delivered.
_Avoid_: Done, finished, merged

**Eviction**:
Deleting a delivered remote ticket's directory from the SDLC home, and on a separate yes its clean, pushed worktrees and merged local branches. It writes nothing upstream, and `/sdlc:intake` brings the ticket back.
_Avoid_: Prune, cleanup, delete, purge

**Qualified reference**:
`{namespace}/{product}/{source}:{id}`: names one ticket on the machine without ambiguity.
_Avoid_: Full reference, absolute reference

### Tickets and how they enter

**Ticket**:
One unit of work with a title, a description and acceptance criteria, identified by its source and id. Either remote or local.
_Avoid_: Issue, work item, task (a task is one ticket type)

**Remote ticket**:
A ticket whose source is GitHub or Azure DevOps. The source is the truth for all of it, the plan and the journal included; the SDLC home holds a mirror of it that any machine can rebuild.

**Local ticket**:
A ticket whose only home is the SDLC home. It has no mirror: its ticket file is the single source of truth.
_Avoid_: Note, draft

**Ticket file**:
The file `raw/ticket.md` of a local ticket, holding its title, description and acceptance criteria.
_Avoid_: Digest, ticket.md (on its own)

**Mirror**:
The non-authoritative, refreshable cache of a remote ticket in its `raw/` directory: its fields, comments, attachments, parent, blockers and labels as the source last reported them. Its journal (`journal/`) and plan (`plan.md`) are mirrored from their comments beside it.
_Avoid_: Digest, snapshot, copy, ticket-fetch

**Revision**:
The marker a source gives for a ticket's current state, such as an Azure DevOps revision number or, where a source has none, a hash of its content. It is recorded when the ticket is mirrored and compared with the live one to learn that the ticket changed.
_Avoid_: Version, drift

**Sync**:
Bringing a ticket's mirror up to date and reading its pull requests: refreshing the mirror when the ticket changed upstream beyond this machine's own journal posts, reading every pull request's status live, and adding one it finds to the plan's Pull requests section. The skills run it themselves, through the `sync` script verb.
_Avoid_: Import (that merges an archive)

**Intake**:
Bringing a ticket into the SDLC home: resolving its reference, filing it, mirroring a remote ticket or adopting a local one, and recording its type.
_Avoid_: Import, ticket-fetch, ticket-digest, ticket-create

**Adoption**:
Filing an input that is not yet a ticket, such as a spec file, pasted text or the current branch, as a local ticket by copying it in after one confirmation. An adopted file's original path is recorded as the ticket's origin and never refreshed.
_Avoid_: Conversion, import, ticket-create

**Ticket type**:
One of five kinds of work: user story, task, bug, spike, tech debt. Decided once at intake, recorded in `ticket.json`, and used by every later skill.
_Avoid_: Issue type, work item type, category

### The code a ticket touches

**Directory**:
A location on the machine that holds files. Every term in this section except _path_ is a kind of directory.
_Avoid_: Folder

**Path**:
The string naming a directory or a file. Always either absolute, or relative to a directory the text names.

**Scan root**:
A directory discovery starts from. Everything in a workspace is reachable from a scan root: beneath it, or by a reference followed out of it.
_Avoid_: Search root, base directory

**Default scan roots**:
The scan roots saved by `/sdlc:setup` in an `sdlc.json`, a `namespace.json` or a `product.json`. A plan starts from the effective list of the ticket's product: the nearest level that sets one.

**Invocation directory**:
The current directory when a skill ran.
_Avoid_: Working directory, cwd

**Repository**:
A local git repository. Named from its remote's URL, the last segment without `.git`; where it has no remote, from its main worktree's directory name.
_Avoid_: Repo

**Remote**:
A repository's hosted copy.
_Avoid_: Origin (that names the default remote, and an adopted ticket's origin is something else)

**Worktree**:
A working copy of a repository, with one branch checked out. Every repository has one main worktree and zero or more linked ones. Referred to by its repository's name, or as `{repository}@{branch}` where the workspace holds more than one worktree of that repository.
_Avoid_: Checkout, clone

**Plain directory**:
A directory in a workspace that is outside every repository. Referred to by its directory name.

**Project**:
A directory holding one unit that is built and changed together, detected by a build or deployment file. It lives in one worktree or plain directory, and it is where code changes happen.
_Avoid_: Service, application, component, module (that names a subdirectory with review rules of its own)

**Workspace**:
Everything a ticket's code work happens in: its repositories with the worktrees the work happens in, its plain directories, and the projects inside them, plus the scan roots it was found from.
_Avoid_: Sandbox, environment (that names a place work is deployed)

### Planning the work

**Plan**:
The confirmed workspace, the pull requests that deliver the ticket, and the work as phases of steps, with each step's status. One plan per ticket. A local ticket's plan is its `plan.md`. A remote ticket's is its plan comment upstream, which `plan.md` mirrors.
_Avoid_: Implementation plan, plan file, digest

**Plan comment**:
The one comment on a remote ticket, first among sdlc's, whose first line is the marker `sdlc-plan` and which holds the plan verbatim. Written only by the `sdlc.py` verbs: `plan publish` posts or edits it, `journal post`, `proof post` and `diagnosis post` open it when their comment comes first, and `sync` edits it to list a new pull request; pinned on GitHub.
_Avoid_: Plan pointer, plan attachment

**Phase**:
A part of a plan with one activity, a scope and the projects it touches. Its status is derived from its steps.
_Avoid_: Stage, milestone

**Step**:
The smallest unit of a plan: one change to one target, with a status.
_Avoid_: Task, subtask

**Activity**:
What a phase does: `TDD`, `Development`, `Testing`, `Design`, `Deployment`, `Documentation`, `Code Review` (planned only for a ship run, see `shared/plan.md`) or `Human Review`.
_Avoid_: Kind, category

**Step status**:
Where a step stands: `Pending`, `In Progress`, `Blocked` or `Done`. The honest record of progress that `plan`, `implement` and `checkpoint` share.
_Avoid_: State

**Re-scope**:
Changing a ticket's deliverable and acceptance criteria after its plan exists, its ticket first and its plan after, around the work already delivered. Run by `/sdlc:rescope`; what it keeps is ADR 0024's.
_Avoid_: Scope change, re-plan (when it names this)

### Branches and worktrees

**Default branch**:
The branch a repository's `origin/HEAD` names, usually `main`.
_Avoid_: Trunk, master

**Protected branch**:
The default branch, plus any branch matching a pattern in `protected_branches` in the effective config.
_Avoid_: Locked branch

**Ticket branch**:
A branch created for one ticket's implementation, cut from `origin/{default branch}` and named from the ticket's type and id.
_Avoid_: Feature branch

**Ticket worktree**:
The linked worktree holding a ticket branch.

### Test-driven development

**TDD phase**:
A plan phase whose activity is `TDD`: its behaviour is written test-first, one slice per step.

**Seam**:
The public boundary a test exercises: a public method, an endpoint, a command handler, a component's rendered output. Behaviour is observed there without reaching inside.
_Avoid_: Test boundary, hook

**Slice**:
One test at one seam plus the least production code that makes it pass. Each step of a TDD phase is one slice, a tracer bullet the next slice builds on.
_Avoid_: Increment, task

**Red**:
A slice's test run before its production code exists, failing on the missing behaviour itself.
_Avoid_: Failing test (a test can fail for the wrong reason)

**Green**:
The same test passing after the least production code that satisfies it.

**Test project**:
A project that holds tests and a runner able to execute them against another project.

**Test-setup phase**:
A `Testing` phase that creates the test project a TDD phase needs, where none can exercise its code yet.

### Research and running scripts

**Artifact**:
A file a run produces that is not a change to the workspace: a scout, its captured output, or a note of what was found. Kept under the ticket directory's `artifacts/`, as a record of how the ticket was investigated, never as a deliverable. A session cache of the machine that made it: what must last goes into the journal or the plan.
_Avoid_: Output, attachment, deliverable

**Scout**:
A small script written to learn a fact by running it, such as how many rows a table holds, rather than by reading. Its output is an artifact.
_Avoid_: Spike (that names a ticket type), experiment, Probe (that names a script kind that asserts a fact)

**Effect**:
What a script does to the world: `read-only`, or `writes`. A script declares it in its header, and the `effect` verb checks the declaration against the code before the script may run without asking.
_Avoid_: Side effect, permission

### Writing scripts

**Script**:
A reusable, environment-configurable script that `/sdlc:script` writes into a script folder, of one script kind per command, which a teammate runs with a profile and without the plugin. It plans before it writes and writes only with `--apply`.
_Avoid_: Scout (that names a script written to learn one fact), tool, utility

**Script kind**:
The contract a command keeps along five axes (what it writes, whether it is interactive, how it resumes, how it is gated, and what `OK` means): `one-off`, `provision`, `teardown`, `probe`, `migrate`, `reconcile`, `report` or `wizard`. Declared on the first line of the command's docstring.
_Avoid_: Type (that names a ticket's kind), purpose, category

**Command**:
One file of a script folder that does one job, named `<verb_noun>.py`, with its own kind and option table, sharing the folder's library and profiles.
_Avoid_: Subcommand, entry point, verb (that names an `sdlc.py` operation)

**Profile**:
A script's settings for one environment, and optionally one scope within it, selected with `--profile <environment>[/<scope>]`: a gitignored folder under the script's `profiles/` holding a `.env` and a `profile.json`. The environment's name decides whether the run is production.
_Avoid_: Connection profile (that names a connection's directory), config, settings file

**Check**:
One fact a script asserts, with an id, a group, what it observed and what it expected, ending `PASS`, `FAIL`, `WARN`, `ERROR` or `SKIPPED`. A group of checks rolls up to one verdict.
_Avoid_: Test, assertion, Claim (that names what a proof settles)

**Probe**:
The script kind that asserts things exist or are live, through several checks per run, writing nothing. Its group verdicts map onto a proof's claims.
_Avoid_: Scout (that names a script written to learn a fact by running it), health check, smoke test

### Recording a session

**Journal**:
A ticket's sequence of journal entries, ordered by the UTC time each was written. A local ticket's journal is the ticket directory's `journal/`. A remote ticket's journal lives upstream, one comment per entry, and its `journal/` is part of the mirror, written only by `fetch`, so another machine or person can resume from the source alone.
_Avoid_: Log, journal.md

**Journal entry**:
One session's self-contained account of itself, carrying forward whatever is still open. The latest is the one a resume reads.
_Avoid_: Checkpoint (that names the act of writing one), note

**Pull requests section**:
The plan's `## Pull requests` section: the URL of each pull request that delivers the ticket's work, and nothing else. Statuses are read live by `sync`, never stored.
_Avoid_: PR list

**Checkpoint**:
The act of recording a session on a ticket: writing a new journal entry, as a file on a local ticket or as a comment upstream on a remote one, and correcting the plan's stale step statuses, published upstream on a remote ticket. Run by `/sdlc:checkpoint`.
_Avoid_: Save, snapshot

### Delivering the work

**Feedback item**:
One thing a pull request's reader said that `/sdlc:address-review` answers: an unresolved review thread, a review body or a conversation comment. Read by `review feedback`.
_Avoid_: Finding (what a review reports before it is posted), comment (one message of a thread)

**Verdict**:
What `/sdlc:address-review` decides about a feedback item: apply, answer, push back or ask to clarify. A proof's verdict on a claim (proved, disproved or inconclusive) is another thing, said of the claim.
_Avoid_: Resolution (a thread is never resolved), decision

**Answered item**:
A feedback item a reply already covers, told by the hidden marker the reply ends with, or in a thread by the user's own last reply. A later run skips it unless the reviewer wrote again.
_Avoid_: Resolved (the host's state of a thread), handled

**Delegate**:
A skill outside sdlc, from another plugin or the repository's own, that `/sdlc:deploy` hands a deployment to, because it suits the situation better than deploy's own procedure. Chosen by judgement each time, never from config.
_Avoid_: Provider (that names the files describing a source), backend

**Companion**:
A plugin whose skills sdlc runs at named points when it is installed, falling back to its own behaviour when it is not: `mattpocock-skills`, whose skills and the steps that run them are listed in `shared/companions.md`. Where it and sdlc solve the same problem, sdlc's own skill runs.
_Avoid_: Delegate (a skill `/sdlc:deploy` hands one deployment to, chosen by judgement each time), dependency

**Worker**:
A subagent an sdlc skill hands bounded work to (a phase, a review, one repository's reads, one check), briefed by `shared/workers.md`. It returns a short report and never asks the user, writes outside the machine or sets a status: the skill that dispatched it checks its work and does those. Dispatched only from the main session.
_Avoid_: Subagent (Claude Code's mechanism, of which a worker is one use), delegate (a skill `/sdlc:deploy` hands a deployment to)

**Ship**:
One autonomous run of a ticket through the whole cycle, from intake to its end point, on one ticket branch with one commit per phase. It asks nothing except at a hard stop, waits for the steps only the developer can take, and decides everything else itself, recording each decision in the journal. Run by `/sdlc:ship`.
_Avoid_: Autopilot, end-to-end run

**Environment**:
A place work is deployed and runs live, such as dev, QA or production: a directory of its own in the environments home (`.environments` under the SDLC home), shared by every product that names it. Its `environment.json` states whether it is production and lists its member connections. A product names the environments it deploys to, in promotion order; a deployment to a production one is a hard stop. `local`, this machine, is reserved: always present, never production, its directory optional.
_Avoid_: Stage, deployment target, workspace

**Member**:
A connection an environment lists in its `connections`: one that reaches a surface in that environment. A connection is a member of at most one environment, takes its production mark in every context, and is seen by every product naming it without a registry entry.
_Avoid_: Linked connection

**Environment instructions**:
An environment's optional `instructions.md`, the last of the three layers of instructions: markdown for the model about acting there as a real user or consumer: which surfaces are entry points and where consumers read, the proof identities, the test data and its cleanup, and the writes allowed and off limits. Written by `/sdlc:prove-setup`; never a fact about using one surface, which is in that surface's or connection's instructions, nor a ticket's specifics.
_Avoid_: Proof notes, runbook

**End point**:
Where a ship run stops: a ready pull request, or a named environment the work is deployed to.

**Hard stop**:
An action a ship run never takes without an explicit yes, because it cannot be undone or it reaches production: merging into a protected branch, deploying to a production environment, changing the upstream ticket's state, or writing through a connection or reaching a production one.
_Avoid_: Gate, checkpoint (that names recording a session)

### Reviewing code

**Review rule**:
One thing that must hold in code, with what goes wrong otherwise and the fix, which `/sdlc:code-review` checks code against. It belongs to a topic, has a code unique there, as in `general/MissingTimeout`, and a severity, set by the file it is written in. Its format is `shared/review-rules.md`.
_Avoid_: Guideline (`guidelines/` names the directory rules are kept in), check (that names one fact a script asserts), standard (that names what a `CLAUDE.md` or a file like it says about code)

**Rule level**:
Where a review rule comes from, which decides the files it applies to and which rule wins: the plugin, the directory under review, or a module in it. The level nearest the file wins.
_Avoid_: Tier (that names how close a proof came to real use), scope

**Module**:
A subdirectory with review rules of its own, which apply to the files beneath it. One module may sit inside another.
_Avoid_: Project (that names a unit built and changed together), component, package

**Finding**:
One defect a code review reports, with its place, severity and fix: a broken review rule or documented standard, or a bug no rule covers, called suspected while part of its path is unconfirmed. What a scout, a spike or a session learns is a finding in the word's ordinary sense.
_Avoid_: Violation, issue (that names what a diagnosis explains), review comment (that names a finding once posted on a pull request)

### Proving the work

**Proof**:
A claim's verdict (proved, disproved or inconclusive) with the tier, method and evidence that settled it, observed this run in the most realistic setting the session could reach. Written by `/sdlc:prove`; its format is `shared/proofs.md`.
_Avoid_: Verification, attestation, test result, Probe (that names a script kind)

**Proof comment**:
One proof run posted on its ticket as one comment, never edited: the marker ``sdlc-proof `{time}` `` on its first line, then a headline line of verdict counts, environment and commit, one block per claim with its evidence, and the details last. Posted by `proof post`, its key images attached; mirrored into the ticket's `proofs/`, and kept there as a file on a local ticket. Journal entries carry no proof.
_Avoid_: Proof entry, proof report (that names the chat report)

**Claim**:
One statement about behaviour that a check can settle: an acceptance criterion, a behaviour a pull request says it adds, or a statement the user gives. A proof settles each claim on its own.
_Avoid_: Assertion, requirement

**Tier**:
How close a proof's evidence came to what a real user or consumer experiences, from T5 (triggered through the claim's entry point and observed on its consumer, as a real user and consumer would) down to T0 (research). Every verdict names the tier it reached.
_Avoid_: Level, confidence

**Entry point**:
The surface a claim's work is triggered through, as a real user or operator triggers it: a web application's pages, an API, the scheduler or command that starts an asynchronous operation. A role a surface plays for one claim, never a property of the surface.
_Avoid_: Trigger, front end

**Consumer**:
The surface a claim's result is read on, as its real consumer reads it: a page, an API response, the store an asynchronous operation writes to. A role a surface plays for one claim; one surface may be both entry point and consumer.
_Avoid_: Reader, downstream

**Proof identity**:
The credential a proof acts with in one environment, the same kind of credential the real user or consumer holds there: a user login for a web application, a service principal or token for an API or a data store. Dedicated to proving or scoped to that environment, never the developer's own account, and held in a connection's secrets file, which the model never reads.
_Avoid_: Test user, bot account, service account (when it names this role)

**Proof plan**:
The writes a proof needs, shown before it runs: per claim, the environment, the entry-point and consumer surfaces with the connections that reach them, the proof identity, the steps, every write they make and the cleanup that undoes them. One yes covers exactly that plan; anything the run would do beyond it asks again.
_Avoid_: Test plan, script approval

**Asynchronous operation**:
Work a system goes on doing after the call that starts it returns, such as a job, a workflow run, a sync or a build. A proof triggers it through its entry-point surface, waits for it in separate short calls, and reads its outcome on its consumer surface; a write that started one is read back, never made again, when its outcome is lost.
_Avoid_: Job, background process (when they name this role)

### Diagnosing an issue

**Issue**:
Something in a running system that does not behave as expected, which a diagnosis explains. It exists before any ticket reports it. A GitHub issue is named in full.
_Avoid_: Issue for the ticket itself (that is a Ticket)

**Diagnosis**:
What causes an issue, with a verdict on how sure that is and the live evidence it rests on. Its verdicts are its own: confirmed when all four checks hold, else probable or undetermined, never a proof's proved, disproved or inconclusive. Written by `/sdlc:troubleshoot`, which stops there and fixes nothing; its format is `shared/diagnoses.md`.
_Avoid_: Root cause analysis, investigation (that names a bug plan's first phase), Proof (that settles a claim about a change)

**Diagnosis comment**:
One diagnosis posted on its ticket as one comment, never edited: the marker ``sdlc-diagnosis `{time}` `` on its first line, then the verdict and cause, the evidence, the impact, the next step and the commit and files that hold the cause, with the details last. Posted by `diagnosis post`; mirrored into the ticket's `diagnoses/`, and kept there as a file on a local ticket. The newest one counts.
_Avoid_: Findings comment, triage note

**Reproduction plan**:
The writes a reproduction needs, shown before it runs in a non-production environment: the causes it separates and the result that would rule each out, with what a Proof plan holds for the writes. One yes covers exactly that plan.
_Avoid_: Repro steps (that names a ticket's own field), Proof plan (that proves a claim)

### Reaching external systems

**Surface**:
What a system exposes for use, the same in every environment it runs in: a web application, a REST API, a database, a CLI, a desktop or mobile build, a library, a queue. A directory of its own in the surfaces home (`.surfaces` under the SDLC home), whose `surface.json` holds its `kind` (`rest`, `database`, `web`, `generic`, `cli`, `desktop`, `mobile`, `library`, `queue` or one of the developer's own) and optionally its `specs` and `keywords`. Shared: products do not list surfaces, and every connection reaching one names it.
_Avoid_: Interface (a code construct), Endpoint (a REST URL), system (when it names what is exposed)

**Surface instructions**:
A surface's optional `instructions.md`, the first of the three layers of instructions, read before the connection's and the environment's: what is true of using the surface in every environment, such as an auth quirk, a paging rule or which spec answers what. At most 200 lines, under the same test as connection instructions.
_Avoid_: Notes, readme

**Connection**:
A named, credentialed way to reach one surface in one environment as one identity, usually as a member of that environment. It names its surface, which holds its kind and specs. It is a directory holding a descriptor and instructions the model reads and a secrets file it never opens, and no credential lives in a ticket or a config file; a namespace or product may list connections outside any environment by profile name under `connections`. Not a ticket source.
_Avoid_: Data source, integration, endpoint, Source (that names the system a ticket lives in)

**Connection profile**:
The name of a connection, and of its directory in the connections home (`.connections` under the SDLC home, or the directory `SDLC_CONNECTIONS_HOME` names), which holds `connection.json` and, optionally, `instructions.md`, `.env` and any other file the connection needs.
_Avoid_: Credentials file, config

**Descriptor**:
A connection's `connection.json`: a JSON object of `surface`, `production`, `env_file`, `keywords` and a `public` object of non-secret values. It defines the connection, and the model reads and edits it.
_Avoid_: Profile file, manifest

**Connection instructions**:
A connection's optional `instructions.md`, the middle of the three layers of instructions: markdown for the model, at most 200 lines, holding only what is critical to using its surface in its environment or as its identity, what the next session would otherwise fail or waste calls finding out, true for any task. A fact true in every environment belongs to the surface instructions, and a workflow's conventions, such as how a proof acts in an environment, to the environment instructions. Sessions add a finding to it only when it passes that test.
_Avoid_: Notes, readme

**Secrets file**:
A connection's `.env`: flat `KEY=VALUE` lines of credentials, read only by the `connection` verb, which injects them into a command and masks them in its output. The model sees its key names, never a value.
_Avoid_: Credentials file, env file (that names a project's own `.env`, which `env_file` may point at)

**Inferred connection**:
A connection a session picks for a question without the user naming it, by matching its name, its surface's name and kind, or its keywords (its own, its surface's and its environment's) against the user's messages, the connections used that session and the session's ticket, never against a file or tool output. It is used only after the user confirms it, and a ship run never infers one.
_Avoid_: Guessed connection, default connection

**Read approval**:
The user's leave to read through a production connection or against a `sensitive` target: their message naming it, or their yes to a question that names it. It lasts the rest of the session while that message or yes is still in the conversation, and it never covers a write.
_Avoid_: Approval (alone), consent
