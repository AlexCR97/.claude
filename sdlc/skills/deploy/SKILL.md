---
name: deploy
description: Deploys a ticket's work to one of its product's environments (dev, QA, production) through a delegate skill, a project command or guided manual steps, and hands a missing environment to `/sdlc:connect`. Use when asked to deploy, release or promote a ticket's work to a named environment.
argument-hint: "<environment> [<ticket reference>] [check] [ship]"
---

# Deploy

Read the [runtime](../../shared/runtime.md) first. Resolve `{sdlc}` from this skill before using paths.

Deploy the work of a ticket to the environment the invocation names. This is the lifecycle step after the pull request; a plan's `Deployment` phase is something else (it changes deployment files, through `implement`). Run scripts as `python "{sdlc}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). Branch rules are `{sdlc}/shared/guard.md`; terms mean what `{sdlc}/GLOSSARY.md` says.

## Inputs

- **The environment**: a name, matched case-insensitively against the names in the product's `environments`. Absent: list them and ask which.
- **The ticket**: a reference, else the ticket this session has been working on. `resolve <reference>` (with `--context {namespace}[/{product}]` when the session has one) reports its `product` and, in `config.environments`, the names of the product's environments. Without a ticket, `resolve --new --title deploy` (with `--context`) reports the product the invocation directory or the session context files under; say which product it is. A ticket in a fallback product (`default`) has no product to deploy: say so, offer `/sdlc:setup` to bind one, and stop.
- **Sync** a ticket first: `sync <reference>` (with `--context`), reported as `{sdlc}/shared/sync.md` says, so its pull requests and their live statuses are known.
- **What to deploy**: the ticket's branch and its pull request from that sync, in the worktrees the plan's Workspace lists; else the invocation directory's repository and branch.
- **`check`**: the literal word. Settle the environments only, as Environments says, and deploy nothing; a product that already lists the environment needs nothing more. `/sdlc:ship` runs it before any work, so a missing environment is settled at the start of the run rather than at its end.
- **`ship`**: the [ship flag](../../shared/conventions.md#ship-runs). It waives the confirmation under Hard stops and confirmations, never the hard stops; setting up a missing environment, a manual step and a user-only delegate are waits it cannot waive.

## Environments

An environment is a directory of its own in the SDLC home, shared by every product that names it, as `{sdlc}/shared/environments.md` says. A product names the ones it deploys to in its `product.json`, as `"environments": ["dev", "qa", "prod"]`, in promotion order. `environment list` reports each one's `production` mark, its member connections and the products naming it; that mark, never the name, decides the hard stops below.

**The product names none, lacks the one named, or names one that does not exist** (`environment check` reports the last). Only `/sdlc:connect` writes an environment or a product's list of them, so this skill prepares the answers and invokes it, with or without `ship`:

1. Discover candidates in the product's repositories: CI workflows (`.github/workflows/`, `azure-pipelines*.yml`, `.gitlab-ci.yml`) and the environments they target, deployment files (per-environment values, overlays, Terraform workspaces, `docker-compose.*`), runbooks in a README or `docs/`, and project or installed skills that deploy (the client’s project skills directory, a skill named `deploy-*`). An existing environment in `environment list` whose name or keywords match is a candidate too: the product only needs to name it.
2. Show one table: each environment's name, its proposed production mark, whether it exists already, and the file or skill that shows it. Propose production when anything points that way (a name like `prod` or `live`, a GitHub environment with required reviewers, a promotion workflow that ends there) or when nothing settles it: a wrong mark of production costs one extra question, a wrong mark of not-production lets a deployment reach production unasked.
3. Invoke `/sdlc:connect new <environment>` through the runtime for the one named, adding `ship` under the flag, with this table and the product as its answers. One that exists already is passed by its own name. The name connect reports, new or existing, is the environment's name from here on. Connect has the developer confirm a new environment's production mark, and adds the name to the product. Under `ship` its preview is a wait.
4. When connect returns, run `resolve` and `environment list` again. Still missing, as after a no to its preview: say what the product names and stop. Otherwise carry on with the deployment, or, under `check`, report the environment's name and the product's environments and stop.

## Choosing how to deploy

Decide each run, from the installed skills and what the repository holds, and say the method and why in one line. The method most specific to this repository and environment wins:

- **A delegate**, chosen and run as [Delegates](../../shared/conventions.md#delegates) says: an installed skill whose description deploys this repository to this environment. Invoke it through the runtime and pass what it takes. An approval flag that waives the merge of a promotion pull request into a protected branch waives a hard stop, so it is never passed. A production deploy skill is often user-only: the user types it.
- **A project command**: a script, Make target, package script or workflow (`gh workflow run`) the repository provides for this environment, including a `migrate` or `provision` command the plan names ([`script.md`](../../shared/script.md)), run with the environment's profile and `--apply` (and `--confirm-production` on production). Run it after the yes or confirmation Hard stops and confirmations asks for.
- **Manual steps**: the deployment is a runbook or exists only in the user's head. Give one step at a time, exactly what to do and where, and wait for the user to say it is done before the next. A long procedure that captures values (secrets, dashboards) can become a `wizard` script with `/sdlc:script`; offer it, and hand the user its command to run in their terminal.

## Hard stops and confirmations

- **A production environment** is a hard stop, with or without `ship`: show the environment, what is deployed (branch, commit, pull request) and the method, then wait for an explicit yes. Anything else (silence, "maybe", a question) is not one.
- **A merge into a protected branch** that the method requires (a release branch, a promotion pull request into a default branch) is a hard stop too, asked the same way. `guard protected --repo <directory>` lists what is protected. The merge goes through its pull request, by the delegate or the platform, after the yes; sdlc's own git commands never write to a protected branch.
- **Any other environment** is a confirmation: ask once before the first write outside the machine, showing the environment, what is deployed and the method. A delegate's own first confirmation is that question; do not ask it twice. Under `ship` it is waived ([ADR 0008](../../docs/adr/0008-a-ship-run-may-commit-push-and-open-pull-requests.md)).

## Proving it landed

The evidence that a deployment landed says the new code is running, not that it works. Once it has landed, when the environment has member connections (`environment list`), offer once to run `/sdlc:prove <reference> --env <environment>`, naming the plan's Proof steps for this environment when it has any. With no members, or no `instructions.md`, say in one line that `/sdlc:prove-setup <environment>` would make it provable. Never prove unasked here; under `ship`, offer nothing: the ship run proves after this skill returns ([ADR 0014](../../docs/adr/0014-a-ship-run-proves-after-deploying.md)).

## Report

The environment and whether it is production, the method, what was deployed (commit and pull request), the evidence that it landed (a green run, a new image tag, the user's word for a manual step), and any step left to the user. Say every decision as it is made: `checkpoint` builds its entry from this conversation.

## Invariants

- Never writes an environment or a product's `environments`: `/sdlc:connect` does, on the developer's yes.
- Nothing reaches a production environment, and nothing merges into a protected branch, without an explicit yes given for that deployment.
- A failed step stops the run: report its output, and change nothing to retry it differently. Rolling back is the user's call.
- Never read, print or store a credential; the tools the method uses hold them.
