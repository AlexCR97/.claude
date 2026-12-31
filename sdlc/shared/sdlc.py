#!/usr/bin/env python3
"""
The command every sdlc skill invokes, so a skill's instructions name one command.

Usage:
    python sdlc.py resolve [<ref>] [--new --title "..."] [--context namespace[/product]]
                           [--coordinate name=value ...]
    python sdlc.py effect <script> [--context namespace[/product]]
    python sdlc.py fetch <ref> [--check | --journal] [--context namespace[/product]]
                           [--coordinate name=value ...]
    python sdlc.py sync <ref> [--pull <url> ...] [--context namespace[/product]]
                          [--coordinate name=value ...]
    python sdlc.py plan publish <ref> --body-file <path> [--context namespace[/product]]
                                [--coordinate name=value ...]
    python sdlc.py journal post <ref> --body-file <path> [--context namespace[/product]]
                                [--coordinate name=value ...]
    python sdlc.py proof post [<ref> | --pr <owner/repository#n>] --dir <proof dir>
                              [--context namespace[/product]] [--coordinate name=value ...]
    python sdlc.py diagnosis post <ref> --body-file <path> [--context namespace[/product]]
                                  [--coordinate name=value ...]
    python sdlc.py guard check --op <operation> [--repo <dir>] [--branch <name>]
                               [--context namespace[/product]]
    python sdlc.py guard protected [--repo <dir>] [--branch <name>] [--context namespace[/product]]
    python sdlc.py archive export [<namespace> | <namespace>/<product> | <ref>] [--out <path>]
                                  [--context namespace[/product]]
    python sdlc.py evict [<namespace> | <namespace>/<product> | <ref>]
                       [--apply --digest <digest> [--include <ticket>]... [--worktrees]]
                       [--context namespace[/product]]
    python sdlc.py archive import <zip> [--apply --digest <digest>
                                  [--take-theirs <ticket>]... [--keep-mine <ticket>]...]
    python sdlc.py connection list [--context namespace[/product]]
    python sdlc.py connection check
    python sdlc.py connection run [--context namespace[/product]] [--approved] [--dry-run]
                                  <profile> -- <command> [<argument> ...]
    python sdlc.py environment list
    python sdlc.py environment check
    python sdlc.py surface list
    python sdlc.py surface check
    python sdlc.py review rules [--at <commit>] <path>...
    python sdlc.py review post --pr <url> --body-file <path> [--dry-run]
    python sdlc.py review feedback --pr <url>
    python sdlc.py review reply --pr <url> --body-file <path>

Exit codes:
    0  ok
    1  error
    3  ambiguous
    4  guard refused the operation
    5  not found upstream
"""

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# A Windows console defaults to a legacy codepage, which turns any non-ASCII
# character in a title or an error into mojibake.
for stream in (sys.stdout, sys.stderr):
    reconfigure = getattr(stream, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(encoding="utf-8", errors="replace")

from sdlclib import (
    archive,
    connections,
    effect,
    environments,
    evict,
    fetch,
    guard,
    importing,
    publish,
    resolve,
    review_feedback,
    review_post,
    review_rules,
    surfaces,
    sync,
)
from sdlclib.errors import EXIT_ERROR, EXIT_OK, EXIT_REFUSED, SdlcError


def emit(data: Mapping[str, object]) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def verb_resolve(args: argparse.Namespace) -> int:
    emit(
        resolve.resolve(
            args.ref, args.new, args.title, args.context, args.coordinate, Path.cwd()
        )
    )
    return EXIT_OK


def verb_effect(args: argparse.Namespace) -> int:
    emit(effect.report(Path(args.script).expanduser(), args.context))
    return EXIT_OK


def verb_fetch(args: argparse.Namespace) -> int:
    run = fetch.fetch
    if args.check:
        run = fetch.check
    elif args.journal:
        run = fetch.mirror_journal
    emit(run(args.ref, args.coordinate, args.context, Path.cwd()))
    return EXIT_OK


def verb_sync(args: argparse.Namespace) -> int:
    emit(
        sync.sync(
            args.ref,
            pull_urls=args.pull,
            coordinate_arguments=args.coordinate,
            context_text=args.context,
            cwd=Path.cwd(),
        )
    )
    return EXIT_OK


def verb_plan(args: argparse.Namespace) -> int:
    emit(
        publish.publish_plan(
            args.ref,
            body_path=args.body_file,
            coordinate_arguments=args.coordinate,
            context_text=args.context,
            cwd=Path.cwd(),
        )
    )
    return EXIT_OK


def verb_journal(args: argparse.Namespace) -> int:
    emit(
        publish.post_journal(
            args.ref,
            body_path=args.body_file,
            coordinate_arguments=args.coordinate,
            context_text=args.context,
            cwd=Path.cwd(),
        )
    )
    return EXIT_OK


def verb_proof(args: argparse.Namespace) -> int:
    emit(
        publish.post_proof(
            args.ref,
            proof_dir=args.dir,
            pull=args.pr,
            coordinate_arguments=args.coordinate,
            context_text=args.context,
            cwd=Path.cwd(),
        )
    )
    return EXIT_OK


def verb_diagnosis(args: argparse.Namespace) -> int:
    emit(
        publish.post_diagnosis(
            args.ref,
            body_path=args.body_file,
            coordinate_arguments=args.coordinate,
            context_text=args.context,
            cwd=Path.cwd(),
        )
    )
    return EXIT_OK


def verb_guard(args: argparse.Namespace) -> int:
    if args.action == "protected":
        emit(guard.protected_branches(args.repo, args.branch, args.context))
        return EXIT_OK
    if not args.op:
        raise SdlcError("guard check takes --op")
    verdict = guard.check(args.op, args.repo, args.branch, args.context)
    emit(verdict)
    return EXIT_OK if verdict["allowed"] else EXIT_REFUSED


def verb_archive(args: argparse.Namespace) -> int:
    if args.action == "export":
        emit(archive.export(args.scope, args.out, args.context, Path.cwd()))
        return EXIT_OK
    if not args.apply:
        emit(importing.report(args.archive, Path.cwd()))
        return EXIT_OK
    if not args.digest:
        raise SdlcError("archive import --apply takes --digest from the report")
    emit(
        importing.apply(
            args.archive,
            digest=args.digest,
            take_theirs=args.take_theirs,
            keep_mine=args.keep_mine,
            cwd=Path.cwd(),
        )
    )
    return EXIT_OK


def verb_evict(args: argparse.Namespace) -> int:
    if args.apply and not args.digest:
        raise SdlcError("evict --apply takes --digest from the listing")
    emit(
        evict.evict(
            args.scope,
            args.context,
            apply=args.apply,
            digest=args.digest,
            include=args.include,
            worktrees=args.worktrees,
        )
    )
    return EXIT_OK


def verb_connection(args: argparse.Namespace) -> int:
    if args.action == "run":
        # argparse keeps the `--` that separates the command from our options.
        command = args.command[1:] if args.command[:1] == ["--"] else args.command
        outcome = connections.run_command(
            args.profile, command, args.context, args.approved, args.dry_run
        )
        emit(outcome)
        return EXIT_REFUSED if outcome.get("refused") else EXIT_OK
    if args.action == "check":
        report = connections.check_connections()
        emit(report)
        return EXIT_OK if report["ok"] else EXIT_ERROR
    emit(connections.list_connections(args.context))
    return EXIT_OK


def verb_environment(args: argparse.Namespace) -> int:
    if args.action == "check":
        report = environments.check_environments()
        emit(report)
        return EXIT_OK if report["ok"] else EXIT_ERROR
    emit(environments.list_environments())
    return EXIT_OK


def verb_surface(args: argparse.Namespace) -> int:
    if args.action == "check":
        report = surfaces.check_surfaces()
        emit(report)
        return EXIT_OK if report["ok"] else EXIT_ERROR
    emit(surfaces.list_surfaces())
    return EXIT_OK


def verb_review(args: argparse.Namespace) -> int:
    if args.action == "post":
        report = review_post.post(args.pr, args.body_file, dry_run=args.dry_run)
        emit(report)
        if "refused" in report and not args.dry_run:
            return EXIT_REFUSED
        return EXIT_ERROR if report.get("not_posted") else EXIT_OK
    if args.action == "feedback":
        report = review_feedback.feedback(args.pr)
        emit(report)
        return EXIT_REFUSED if "refused" in report else EXIT_OK
    if args.action == "reply":
        report = review_feedback.reply(args.pr, args.body_file)
        emit(report)
        if "refused" in report:
            return EXIT_REFUSED
        return EXIT_ERROR if report["not_posted"] else EXIT_OK
    emit(review_rules.rules(args.paths, Path.cwd(), revision=args.at))
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sdlc.py", description=__doc__)
    verbs = parser.add_subparsers(dest="verb", required=True)

    resolving = verbs.add_parser(
        "resolve", help="report where a ticket lives or would be filed"
    )
    resolving.add_argument("ref", nargs="?")
    resolving.add_argument(
        "--new",
        action="store_true",
        help="report where a new local ticket would be filed",
    )
    resolving.add_argument("--title", help="the new ticket's title")
    resolving.add_argument(
        "--context",
        help="the session's namespace[/product]; it prefers, and never moves a filed ticket",
    )
    resolving.add_argument(
        "--coordinate",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="where the ticket lives upstream, once per coordinate",
    )
    resolving.set_defaults(handler=verb_resolve)

    effecting = verbs.add_parser(
        "effect", help="report whether a script may run without asking"
    )
    effecting.add_argument("script")
    effecting.add_argument(
        "--context",
        help="the ticket's namespace[/product], whose `sensitive` targets apply",
    )
    effecting.set_defaults(handler=verb_effect)

    fetching = verbs.add_parser(
        "fetch", help="mirror a ticket from its source into the ticket's raw/ directory"
    )
    fetching.add_argument(
        "ref", help="a reference that names its source, as github:1234"
    )
    fetching.add_argument(
        "--context",
        help="the session's namespace[/product]; it prefers, and never moves a filed ticket",
    )
    fetching.add_argument(
        "--coordinate",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="where the ticket lives upstream, once per coordinate",
    )
    fetch_mode = fetching.add_mutually_exclusive_group()
    fetch_mode.add_argument(
        "--check",
        action="store_true",
        help="compare the recorded revision with the live one and write nothing",
    )
    fetch_mode.add_argument(
        "--journal",
        action="store_true",
        help="mirror only the journal entries upstream into journal/",
    )
    fetching.set_defaults(handler=verb_fetch)

    syncing = verbs.add_parser(
        "sync",
        help="refresh a ticket's mirror when it changed upstream, and read its pull requests' statuses",
    )
    syncing.add_argument("ref", help="the ticket's reference, as github:1234")
    syncing.add_argument(
        "--pull",
        action="append",
        default=[],
        metavar="URL",
        help="a pull request that delivers the ticket, to add to its record, once per URL",
    )
    syncing.add_argument(
        "--context",
        help="the session's namespace[/product]; it prefers, and never moves a filed ticket",
    )
    syncing.add_argument(
        "--coordinate",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="where the ticket lives upstream, once per coordinate",
    )
    syncing.set_defaults(handler=verb_sync)

    planning = verbs.add_parser(
        "plan", help="write a remote ticket's plan upstream, then read it back"
    )
    planning.add_argument("action", choices=["publish"])
    planning.add_argument("ref", help="the ticket's reference, as github:1234")
    planning.add_argument(
        "--body-file", required=True, help="the plan, as plan.md holds it"
    )
    planning.add_argument(
        "--context",
        help="the session's namespace[/product]; it prefers, and never moves a filed ticket",
    )
    planning.add_argument(
        "--coordinate",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="where the ticket lives upstream, once per coordinate",
    )
    planning.set_defaults(handler=verb_plan)

    journaling = verbs.add_parser(
        "journal", help="post a journal entry on a remote ticket, then mirror it back"
    )
    journaling.add_argument("action", choices=["post"])
    journaling.add_argument("ref", help="the ticket's reference, as github:1234")
    journaling.add_argument(
        "--body-file",
        required=True,
        help="the entry in its posted form, marker line first",
    )
    journaling.add_argument(
        "--context",
        help="the session's namespace[/product]; it prefers, and never moves a filed ticket",
    )
    journaling.add_argument(
        "--coordinate",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="where the ticket lives upstream, once per coordinate",
    )
    journaling.set_defaults(handler=verb_journal)

    proving = verbs.add_parser(
        "proof",
        help="post a proof directory as one comment, its images attached, then mirror it back",
    )
    proving.add_argument("action", choices=["post"])
    proving.add_argument(
        "ref", nargs="?", help="the ticket's reference, as github:1234; none with --pr"
    )
    proving.add_argument(
        "--dir",
        required=True,
        help="the proof directory: comment.md, marker line first, and the images it references",
    )
    proving.add_argument(
        "--pr",
        help="a pull request with no ticket, as owner/repository#n; posted to, never mirrored",
    )
    proving.add_argument(
        "--context",
        help="the session's namespace[/product]; it prefers, and never moves a filed ticket",
    )
    proving.add_argument(
        "--coordinate",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="where the ticket lives upstream, once per coordinate",
    )
    proving.set_defaults(handler=verb_proof)

    diagnosing = verbs.add_parser(
        "diagnosis", help="post a diagnosis as one comment, then mirror it back"
    )
    diagnosing.add_argument("action", choices=["post"])
    diagnosing.add_argument("ref", help="the ticket's reference, as github:1234")
    diagnosing.add_argument(
        "--body-file",
        required=True,
        help="the file holding the diagnosis comment, marker line first",
    )
    diagnosing.add_argument(
        "--context",
        help="the session's namespace[/product]; it prefers, and never moves a filed ticket",
    )
    diagnosing.add_argument(
        "--coordinate",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="where the ticket lives upstream, once per coordinate",
    )
    diagnosing.set_defaults(handler=verb_diagnosis)

    guarding = verbs.add_parser(
        "guard", help="ask whether an operation may run on a branch"
    )
    guarding.add_argument("action", choices=["check", "protected"])
    guarding.add_argument(
        "--op", help=f"the operation to check: {', '.join(guard.OPERATIONS)}"
    )
    guarding.add_argument(
        "--repo", help="a directory inside the repository (default: the current one)"
    )
    guarding.add_argument(
        "--branch", help="the branch to judge (default: the one checked out in --repo)"
    )
    guarding.add_argument(
        "--context",
        help="the session's namespace[/product], whose protected_branches apply",
    )
    guarding.set_defaults(handler=verb_guard)

    archiving = verbs.add_parser(
        "archive",
        help="write the SDLC home, or part of it, to a zip, or merge one into it",
    )
    actions = archiving.add_subparsers(dest="action", required=True)

    exporting = actions.add_parser("export", help="write a zip of the SDLC home")
    exporting.add_argument(
        "scope",
        nargs="?",
        help="a namespace, namespace/product or ticket reference "
        "(default: the whole home)",
    )
    exporting.add_argument(
        "--out",
        help="the zip to write, or an existing directory to write it in "
        "(default: the current directory)",
    )
    exporting.add_argument(
        "--context",
        help="the session's namespace[/product]; it decides which ticket a reference means first",
    )

    importing_zip = actions.add_parser(
        "import", help="merge a zip `archive export` wrote into the SDLC home"
    )
    importing_zip.add_argument("archive", help="the zip to import")
    importing_zip.add_argument(
        "--apply",
        action="store_true",
        help="write the merge the report described (default: report only)",
    )
    importing_zip.add_argument(
        "--digest", help="--apply: the digest the report printed"
    )
    importing_zip.add_argument(
        "--take-theirs",
        action="append",
        default=[],
        metavar="TICKET",
        help="--apply: take the archive's side of a conflicting ticket, "
        "once per ticket, by its qualified reference",
    )
    importing_zip.add_argument(
        "--keep-mine",
        action="append",
        default=[],
        metavar="TICKET",
        help="--apply: keep this home's side of a conflicting ticket",
    )
    archiving.set_defaults(handler=verb_archive)

    evicting = verbs.add_parser(
        "evict",
        help="list the delivered remote tickets in a scope, and delete the batch listed",
    )
    evicting.add_argument(
        "scope",
        nargs="?",
        help="a namespace, namespace/product or ticket reference "
        "(default: the whole home)",
    )
    evicting.add_argument(
        "--context",
        help="the session's namespace[/product]; it decides which ticket a reference means first",
    )
    evicting.add_argument(
        "--apply",
        action="store_true",
        help="delete the batch the listing named (default: list only)",
    )
    evicting.add_argument("--digest", help="--apply: the digest the listing printed")
    evicting.add_argument(
        "--include",
        action="append",
        default=[],
        metavar="TICKET",
        help="--apply: evict a held-back ticket too, once per ticket, by its qualified reference",
    )
    evicting.add_argument(
        "--worktrees",
        action="store_true",
        help="--apply: also remove each evicted ticket's clean, pushed worktrees, "
        "and the local branches whose pull request merged",
    )
    evicting.set_defaults(handler=verb_evict)

    connecting = verbs.add_parser(
        "connection",
        help="list, check or run a command with a connection's variables",
    )
    connection_actions = connecting.add_subparsers(dest="action", required=True)
    listing = connection_actions.add_parser(
        "list", help="list the profiles, never their values"
    )
    listing.add_argument(
        "--context",
        help="the session's namespace[/product], whose registry of connections applies",
    )
    connection_actions.add_parser(
        "check", help="validate every profile, reporting key names only"
    )
    running = connection_actions.add_parser(
        "run", help="run a command with a profile's variables in its environment"
    )
    running.add_argument(
        "--context",
        help="the session's namespace[/product], whose registry of connections applies",
    )
    running.add_argument(
        "--approved",
        action="store_true",
        help="the user approved this run: lifts the production refusal",
    )
    running.add_argument(
        "--dry-run",
        action="store_true",
        help="run nothing: report the variable names, the command and any refusal",
    )
    running.add_argument("profile")
    running.add_argument(
        "command",
        nargs=argparse.REMAINDER,
        help="`--`, then the command; the options above go before the profile",
    )
    connecting.set_defaults(handler=verb_connection)

    environmenting = verbs.add_parser(
        "environment", help="list or check the environments and what names them"
    )
    environment_actions = environmenting.add_subparsers(dest="action", required=True)
    environment_actions.add_parser(
        "list", help="list the environments with their connections and products"
    )
    environment_actions.add_parser(
        "check", help="validate every environment and what it and the products name"
    )
    environmenting.set_defaults(handler=verb_environment)

    surfacing = verbs.add_parser(
        "surface", help="list or check the surfaces and the connections naming them"
    )
    surface_actions = surfacing.add_subparsers(dest="action", required=True)
    surface_actions.add_parser(
        "list", help="list the surfaces with the connections that reach them"
    )
    surface_actions.add_parser(
        "check", help="validate every surface and warn about one no connection names"
    )
    surfacing.set_defaults(handler=verb_surface)

    reviewing = verbs.add_parser(
        "review",
        help="report which review rules apply to files, post findings on a pull request, "
        "or list and answer the feedback on one",
    )
    review_actions = reviewing.add_subparsers(dest="action", required=True)
    ruling = review_actions.add_parser(
        "rules", help="list the rules that apply to each file, and why"
    )
    ruling.add_argument(
        "paths",
        nargs="+",
        metavar="path",
        help="a reviewed file, or a folder standing for the files in it",
    )
    ruling.add_argument(
        "--at",
        metavar="COMMIT",
        help="read the directory's and modules' rules from this commit, "
        "and list the rule files that differ from it; a path only it has is accepted",
    )
    posting = review_actions.add_parser(
        "post", help="post the chosen findings of a review on a pull request"
    )
    posting.add_argument(
        "--pr",
        required=True,
        metavar="URL",
        help="a GitHub or Azure DevOps pull request",
    )
    posting.add_argument(
        "--body-file",
        required=True,
        help="JSON: the full `commit` reviewed, a `summary` and the `findings`, each with "
        "its `file`, `line`, `severity` and `text`, and optionally `end_line`, `code`, "
        "`again`, which posts it although another's comment there already raises it, and "
        "`skip`, which never posts it",
    )
    posting.add_argument(
        "--dry-run",
        action="store_true",
        help="send nothing: print what would be posted, and the comments already there",
    )
    listing_feedback = review_actions.add_parser(
        "feedback", help="list the unanswered feedback on a pull request"
    )
    listing_feedback.add_argument(
        "--pr",
        required=True,
        metavar="URL",
        help="a GitHub or Azure DevOps pull request",
    )
    replying = review_actions.add_parser(
        "reply", help="answer feedback on a pull request, resolving nothing"
    )
    replying.add_argument(
        "--pr",
        required=True,
        metavar="URL",
        help="a GitHub or Azure DevOps pull request",
    )
    replying.add_argument(
        "--body-file",
        required=True,
        help="JSON: `replies`, each with the `item` id `review feedback` listed, "
        "the `text` to answer it with and the number of `comments` it listed",
    )
    reviewing.set_defaults(handler=verb_review)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        return args.handler(args)
    except SdlcError as error:
        print(f"ERROR: {error.message}", file=sys.stderr)
        if error.hint:
            print(f"HINT: {error.hint}", file=sys.stderr)
        return error.code


if __name__ == "__main__":
    sys.exit(main())
