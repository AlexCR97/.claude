# Move the existing Claude checkout after merge

## Before cutover

1. Confirm the migration PR is merged. Pause agent writes and close programs
   using worktrees. Keep the original main checkout at its current revision
   until the replacement is ready.
2. Record `git remote -v`, `git worktree list --porcelain`, `git branch -vv`,
   `git stash list` and `git log --branches --not --remotes --oneline`.
   Run `git status --short --branch` in every listed working tree, including
   external ones. Record each HEAD and preserve all local changes.
3. Securely back up the main checkout including hidden Git metadata, linked
   worktree pointers, ignored settings and runtime data. Back up external
   worktrees separately. Verify the backup before proceeding. Never stage
   machine-specific files. Stop if the new destination exists or tracked
   edits in the main checkout have not been reconciled.

## Rename and relocate

1. Rename the existing GitHub repository from `AlexCR97/.claude` to
   `AlexCR97/agents`. Keep the marketplace and plugin names. Update the
   origin to `git@github.com:AlexCR97/agents.git` and fetch. Check that
   origin/main includes the merge. Update active owner/repository references
   in installation docs, issue tracker guidance and marketplace registrations
   through a follow-up branch. Preserve historical ADRs and ticket identities.
2. Create an empty `~/repos/agents`. Copy the main checkout's complete
   `.git` directory there while Git is idle, preserving refs, configuration,
   index, worktree metadata and local objects. Keep the original metadata
   offline as a rollback copy. Never operate both copies simultaneously.
   If core.worktree or alternates are set, verify their resolved paths first.
3. In the empty replacement, materialize the clean index with
   `git checkout-index --all`. Run `git worktree repair` from the replacement
   using the recorded absolute linked worktree paths. Leave their directories
   in place, including those under the old home. Verify each common Git
   directory now points to the replacement. Check every branch, HEAD and
   status against the inventory. Fast-forward main with `git merge --ff-only
   origin/main` only after confirming a clean tracked tree. Stop on divergence.
4. Compare the original tracked-file inventory against the backup. Before
   installation, archive **every unchanged old tracked file at an installer
   destination**, even when its contents match the new source. Include
   `CLAUDE.md`, rules, skill examples, `skills/relay/copy-to-clipboard.ps1`
   and `skills/open-with/apps/*.md`. A dry run omits identical files because
   the installer leaves them unmanaged. Record the archived paths and exclude
   them from later cleanup. Stop on modified files and reconcile them first.
   Keep user-created files, settings, credentials, sessions and linked
   worktrees intact. Never move the entire Claude home.
5. From the replacement run `python scripts/install.py --all --dry-run`,
   resolve conflicts, install and verify as in the README. Re-register local
   marketplaces against the replacement path. Run the client checks.
6. Once verified, retire the original main Git metadata into the private
   backup and archive remaining unchanged tracked source files individually,
   excluding all installer destinations. Verify all linked worktrees again.
   Keep the root CLAUDE.md in the new checkout repository-scoped by replacing its transitional personal
   imports with `@AGENTS.md` in the post-move follow-up. Remove the redundant
   nested import at that time. The installed global file stays independent.
   Finish by running `python scripts/install.py --all` and then
   `python scripts/verify.py` from the replacement. Confirm the relay script
   and open-with app definitions are still present.

## Rollback

Stop writes. Preserve any new work first. Restore the original metadata,
tracked source files, managed configuration and worktree pointers from
backup. Run `git worktree repair` from the restored main checkout and compare
the inventory again. Point origin at the actual current GitHub name.
Restore previous plugin registrations and restart both clients.
Do not delete the replacement until all local work has been accounted for.
