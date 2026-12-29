"""The review rules that apply to each file, through `review rules`."""

import os
import shutil
from pathlib import Path

import pytest
from conftest import git

PLUGIN_GUIDELINES = (
    Path(__file__).resolve().parents[1] / "skills" / "code-review" / "guidelines"
)


def write(root: Path, name: str, text: str = "x\n") -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def review(run_cli, root, *argv, **options):
    result = run_cli("review", "rules", *argv, cwd=root, **options)
    assert result.code == 0, result.err
    return result.json


def group_of(report, name):
    (group,) = [group for group in report["groups"] if name in group["files"]]
    return group


def rules_of(report, name):
    """The rules that apply to one file, by `{topic}/{code}`."""
    by_id = {rule["id"]: rule for rule in report["rules"]}
    return {
        f"{rule['topic']}/{rule['code']}": rule
        for rule in (by_id[rule_id] for rule_id in group_of(report, name)["rules"])
    }


def test_a_file_gets_the_plugins_general_rules_and_those_of_its_language(
    run_cli, repository
):
    write(repository.path, "src/Billing.cs")

    report = review(run_cli, repository.path, "src/Billing.cs")

    rules = rules_of(report, "src/Billing.cs")
    assert {rule["topic"] for rule in rules.values()} == {"general", "smells", "csharp"}
    assert rules["general/UntrustedInput"]["severity"] == "critical"
    rule = rules["csharp/AsyncLambdaAsAction"]
    assert rule["id"] == "csharp/AsyncLambdaAsAction@plugin"
    assert rule["severity"] == "high"
    assert rule["level"] == "plugin"
    assert Path(rule["source"]) == PLUGIN_GUIDELINES / "csharp" / "high.md"
    assert rule["title"] == "An async lambda is never passed where an `Action` is taken"
    assert "async void" in rule["text"]
    assert "## " not in rule["text"]


def test_a_touched_language_with_no_topic_is_named(run_cli, repository):
    write(repository.path, "src/Billing.cs")
    write(repository.path, "tools/seed.go")

    report = review(run_cli, repository.path, "src/Billing.cs", "tools/seed.go")

    assert report["languages_without_topic"] == ["go"]
    assert group_of(report, "tools/seed.go")["language"] == "go"
    assert {rule["topic"] for rule in rules_of(report, "tools/seed.go").values()} == {
        "general",
        "smells",
    }


def test_every_rule_the_plugin_ships_resolves(run_cli, repository):
    names = ["Billing.cs", "billing.py"]
    for name in names:
        write(repository.path, name)

    report = review(run_cli, repository.path, *names)

    assert report["skipped"] == []
    shipped = {folder.name for folder in PLUGIN_GUIDELINES.iterdir()}
    assert {rule["topic"] for rule in report["rules"]} == shipped
    # A heading at another depth is no rule: its text joins the rule above it.
    assert [
        rule["id"] for rule in report["rules"] if rule["text"].count("**Fix**: ") != 1
    ] == []


def test_every_smell_says_it_is_a_judgement_call(run_cli, repository):
    write(repository.path, "Billing.cs")

    report = review(run_cli, repository.path, "Billing.cs")

    smells = [rule for rule in report["rules"] if rule["topic"] == "smells"]
    assert len(smells) == 12
    assert all(rule["text"].startswith("Judgement call. ") for rule in smells)


def test_a_folder_stands_for_the_files_git_does_not_ignore(run_cli, repository):
    write(repository.path, ".gitignore", "bin/\n")
    write(repository.path, "src/Billing.cs")
    write(repository.path, "src/bin/Built.cs")
    write(repository.path, "Other.cs")

    report = review(run_cli, repository.path, "src")

    assert [group["files"] for group in report["groups"]] == [["src/Billing.cs"]]


def test_a_path_that_does_not_exist_is_an_error(run_cli, repository):
    result = run_cli("review", "rules", "src/Gone.cs", cwd=repository.path)

    assert result.code == 1
    assert "src/Gone.cs" in result.err


def guideline(root, name, *rules, folder="."):
    """Write a guidelines file of `folder`, one `## CODE: title` section per rule."""
    return write(
        root,
        f"{folder}/.sdlc/code-review/guidelines/{name}",
        "# Rules\n\n"
        + "\n".join(f"## {rule}\n\nWhy, and how to fix it.\n" for rule in rules),
    )


def test_the_directorys_rules_add_to_the_plugins_and_replace_a_shared_code(
    run_cli, repository
):
    write(repository.path, "src/Billing.cs")
    guideline(repository.path, "tenancy/high.md", "TEN-1: Every query names a tenant")
    guideline(
        repository.path,
        "csharp/medium.md",
        "AsyncLambdaAsAction: Use `Parallel.ForEachAsync`",
    )

    report = review(run_cli, repository.path, "src/Billing.cs")

    rules = rules_of(report, "src/Billing.cs")
    assert rules["general/UntrustedInput"]["level"] == "plugin"
    assert rules["tenancy/TEN-1"]["level"] == "directory"
    assert (
        rules["tenancy/TEN-1"]["source"]
        == ".sdlc/code-review/guidelines/tenancy/high.md"
    )
    assert rules["csharp/AsyncLambdaAsAction"]["title"] == "Use `Parallel.ForEachAsync`"
    assert rules["csharp/AsyncLambdaAsAction"]["severity"] == "medium"
    assert "csharp/AsyncLambdaAsAction@plugin" not in [
        rule["id"] for rule in report["rules"]
    ]
    assert report["overrides"] == [
        {
            "topic": "csharp",
            "code": "AsyncLambdaAsAction",
            "level": "directory",
            "severity": "medium",
            "source": ".sdlc/code-review/guidelines/csharp/medium.md",
            "replaces": [
                {
                    "level": "plugin",
                    "severity": "high",
                    "source": (PLUGIN_GUIDELINES / "csharp" / "high.md").as_posix(),
                }
            ],
        }
    ]


def test_the_nearest_module_wins_for_the_files_beneath_it_only(run_cli, repository):
    guideline(
        repository.path, "csharp/high.md", "AsyncLambdaAsAction: From the directory"
    )
    guideline(
        repository.path,
        "csharp/high.md",
        "AsyncLambdaAsAction: From the api",
        folder="src/api",
    )
    guideline(
        repository.path,
        "csharp/low.md",
        "AsyncLambdaAsAction: From billing",
        folder="src/api/billing",
    )
    names = [
        "src/web/Page.cs",
        "src/api/Startup.cs",
        "src/api/billing/deep/Invoice.cs",
    ]
    for name in names:
        write(repository.path, name)

    report = review(run_cli, repository.path, *names)

    won = {name: rules_of(report, name)["csharp/AsyncLambdaAsAction"] for name in names}
    assert {name: rule["title"] for name, rule in won.items()} == {
        "src/web/Page.cs": "From the directory",
        "src/api/Startup.cs": "From the api",
        "src/api/billing/deep/Invoice.cs": "From billing",
    }
    nearest = won["src/api/billing/deep/Invoice.cs"]
    assert nearest["level"] == "module:src/api/billing"
    assert nearest["severity"] == "low"
    assert (
        nearest["source"]
        == "src/api/billing/.sdlc/code-review/guidelines/csharp/low.md"
    )
    assert (
        rules_of(report, "src/web/Page.cs")["general/UntrustedInput"]["level"]
        == "plugin"
    )
    replaced = {entry["level"]: entry["replaces"] for entry in report["overrides"]}
    assert [farther["level"] for farther in replaced["module:src/api/billing"]] == [
        "module:src/api",
        "directory",
        "plugin",
    ]


def turn_off(root, topic, *entries, folder="."):
    return write(
        root,
        f"{folder}/.sdlc/code-review/guidelines/{topic}/off.md",
        "# Off\n\n" + "".join(f"- {entry}\n" for entry in entries),
    )


def test_a_rule_turned_off_is_left_out_and_reported_with_its_reason(
    run_cli, repository
):
    turn_off(
        repository.path,
        "csharp",
        "AsyncLambdaAsAction: Our analyzer\n  already reports it.",
    )
    guideline(
        repository.path,
        "csharp/high.md",
        "AsyncLambdaAsAction: Back on",
        folder="src/api",
    )
    write(repository.path, "src/web/Page.cs")
    write(repository.path, "src/api/Startup.cs")

    report = review(run_cli, repository.path, "src/web/Page.cs", "src/api/Startup.cs")

    assert "csharp/AsyncLambdaAsAction" not in rules_of(report, "src/web/Page.cs")
    assert (
        rules_of(report, "src/api/Startup.cs")["csharp/AsyncLambdaAsAction"]["title"]
        == "Back on"
    )
    assert report["off"] == [
        {
            "id": "csharp/AsyncLambdaAsAction@directory",
            "topic": "csharp",
            "code": "AsyncLambdaAsAction",
            "title": "An async lambda is never passed where an `Action` is taken",
            "severity": "high",
            "level": "directory",
            "source": ".sdlc/code-review/guidelines/csharp/off.md",
            "reason": "Our analyzer already reports it.",
        }
    ]
    assert group_of(report, "src/web/Page.cs")["off"] == [
        "csharp/AsyncLambdaAsAction@directory"
    ]
    assert group_of(report, "src/api/Startup.cs")["off"] == []
    assert report["skipped"] == []


def test_an_off_entry_with_no_reason_or_an_unknown_code_is_a_problem(
    run_cli, repository
):
    turn_off(
        repository.path,
        "general",
        "UntrustedInput",
        "SEC-999: Not ours",
        "the naming one",
    )
    write(repository.path, "src/Billing.cs")

    report = review(run_cli, repository.path, "src/Billing.cs")

    assert "general/UntrustedInput" in rules_of(report, "src/Billing.cs")
    assert report["off"] == []
    off_file = ".sdlc/code-review/guidelines/general/off.md"
    assert [
        (entry["file"], entry["line"], entry["reason"]) for entry in report["skipped"]
    ] == [
        (
            off_file,
            3,
            "UntrustedInput is turned off with no reason, so it still applies",
        ),
        (off_file, 4, "SEC-999 is no rule of `general` at this level or a farther one"),
        (
            off_file,
            5,
            "the entry does not start with a rule's code, as `- CODE: reason`",
        ),
    ]


def test_what_is_written_wrong_is_reported_as_skipped_and_stops_nothing(
    run_cli, repository
):
    folder = ".sdlc/code-review/guidelines"
    guideline(repository.path, "tenancy/High.md", "TEN-1: Wrong file name")
    guideline(repository.path, "loose.md", "TEN-1: In no topic")
    guideline(repository.path, "tenancy/low.md", "TEN-2: Used again below its first")
    guideline(
        repository.path,
        "tenancy/critical.md",
        "TEN-2: Every query names a tenant",
        "Always log the tenant",
        "TEN-3: A tenant is never logged",
        "TEN-3: Used again in one file",
    )
    write(repository.path, f"{folder}/tenancy/medium.md", "### TEN-4: Too deep\n")
    write(
        repository.path,
        f"{folder}/csharp/off.md",
        "## AsyncLambdaAsAction: Not a list item\n",
    )
    write(repository.path, "src/Billing.cs")

    report = review(run_cli, repository.path, "src/Billing.cs")

    rules = rules_of(report, "src/Billing.cs")
    assert {
        key: rule["title"] for key, rule in rules.items() if rule["topic"] == "tenancy"
    } == {
        "tenancy/TEN-2": "Every query names a tenant",
        "tenancy/TEN-3": "A tenant is never logged",
    }
    names = "critical.md, high.md, medium.md, low.md or off.md"
    assert [tuple(entry.values()) for entry in report["skipped"]] == [
        (f"{folder}/csharp/off.md", None, "the file holds no `- CODE: reason`"),
        (f"{folder}/loose.md", None, f"a rules file is {{topic}}/ and {names}"),
        (f"{folder}/tenancy/High.md", None, f"a rules file is {{topic}}/ and {names}"),
        (
            f"{folder}/tenancy/critical.md",
            7,
            "the heading 'Always log the tenant' has no code, as `## CODE: title`",
        ),
        (
            f"{folder}/tenancy/critical.md",
            15,
            f"TEN-3 is already used in `tenancy` by {folder}/tenancy/critical.md",
        ),
        (
            f"{folder}/tenancy/low.md",
            3,
            f"TEN-2 is already used in `tenancy` by {folder}/tenancy/critical.md",
        ),
        (f"{folder}/tenancy/medium.md", None, "the file holds no `## CODE: title`"),
    ]


def test_a_heading_inside_a_code_fence_is_part_of_its_rule(run_cli, repository):
    write(
        repository.path,
        ".sdlc/code-review/guidelines/tenancy/high.md",
        "## TEN-1: First\n\n```python\n## TEN-9: a comment\n```\n\n## TEN-2: Second\n",
    )
    write(repository.path, "src/Billing.cs")

    report = review(run_cli, repository.path, "src/Billing.cs")

    rules = rules_of(report, "src/Billing.cs")
    assert "tenancy/TEN-9" not in rules
    assert rules["tenancy/TEN-1"]["text"] == "```python\n## TEN-9: a comment\n```"
    assert rules["tenancy/TEN-2"]["title"] == "Second"


def test_an_entry_inside_a_code_fence_turns_nothing_off(run_cli, repository):
    write(
        repository.path,
        ".sdlc/code-review/guidelines/general/off.md",
        "```markdown\n- UntrustedInput: example only\n```\n\n"
        "- MissingTimeout: The gateway sets it\n",
    )
    write(repository.path, "src/Billing.cs")

    report = review(run_cli, repository.path, "src/Billing.cs")

    assert "general/UntrustedInput" in rules_of(report, "src/Billing.cs")
    assert [entry["code"] for entry in report["off"]] == ["MissingTimeout"]
    assert report["skipped"] == []


def test_a_code_fence_that_never_closes_is_reported_with_its_line(run_cli, repository):
    folder = ".sdlc/code-review/guidelines/general"
    write(
        repository.path,
        f"{folder}/high.md",
        "## TEN-1: First\n\n```python\nrows = []\n\n## TEN-2: Second\n",
    )
    write(
        repository.path,
        f"{folder}/off.md",
        "- MissingTimeout: The gateway sets it\n\n~~~\n- UntrustedInput: Lost\n",
    )
    write(repository.path, "src/Billing.cs")

    report = review(run_cli, repository.path, "src/Billing.cs")

    rules = rules_of(report, "src/Billing.cs")
    assert "general/TEN-1" in rules
    assert "general/TEN-2" not in rules
    assert "general/UntrustedInput" in rules
    assert [entry["code"] for entry in report["off"]] == ["MissingTimeout"]
    reason = "the code fence never closes, so no rule or entry after it was read"
    assert [tuple(entry.values()) for entry in report["skipped"]] == [
        (f"{folder}/high.md", 3, reason),
        (f"{folder}/off.md", 3, reason),
    ]


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The developer's home folder, its SDLC home inside it as on a real machine."""
    folder = tmp_path / "home"
    folder.mkdir()
    for variable in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(variable, str(folder))
    return folder


def test_outside_git_the_highest_folder_holding_rules_is_the_root(run_cli, home):
    project = home / "work" / "shop"
    guideline(project, "tenancy/high.md", "TEN-1: From the shop")
    guideline(project, "tenancy/high.md", "TEN-1: From the api", folder="src/api")
    guideline(home, "tenancy/high.md", "TEN-2: From the home folder")
    write(project, "src/api/Startup.cs")

    report = review(run_cli, project / "src" / "api", "Startup.cs", home=home / ".sdlc")

    assert Path(report["root"]) == project.resolve()
    assert report["root_found_by"] == "rules folder"
    rules = rules_of(report, "src/api/Startup.cs")
    assert rules["tenancy/TEN-1"]["level"] == "module:src/api"
    assert "tenancy/TEN-2" not in rules
    assert report["overrides"][0]["replaces"][0]["level"] == "directory"


def test_outside_git_with_no_rules_the_root_is_the_working_directory(run_cli, home):
    project = home / "work" / "shop"
    write(project, "src/Billing.cs")
    write(project, ".cache/Old.cs")

    report = review(run_cli, project, ".")

    assert Path(report["root"]) == project.resolve()
    assert report["root_found_by"] == "working directory"
    assert [group["files"] for group in report["groups"]] == [["src/Billing.cs"]]
    assert {rule["level"] for rule in report["rules"]} == {"plugin"}


def test_a_file_outside_the_working_directory_gets_the_plugins_rules(run_cli, home):
    billing = write(home / "work", "Billing.cs")
    write(home / "work", "CLAUDE.md")
    (home / "elsewhere").mkdir()

    report = review(run_cli, home / "elsewhere", str(billing))

    name = billing.resolve().as_posix()
    assert rules_of(report, name)["csharp/AsyncLambdaAsAction"]["level"] == "plugin"
    assert [entry["level"] for entry in group_of(report, name)["precedence"]] == [
        "plugin"
    ]


def test_rules_in_one_of_two_folders_make_it_a_module_of_the_working_directory(
    run_cli, home
):
    work = home / "work"
    guideline(work, "tenancy/high.md", "TEN-1: From the api", folder="api")
    write(work, "api/Startup.cs")
    write(work, "web/Page.cs")

    report = review(run_cli, work, "api", "web")

    assert report["root_found_by"] == "working directory"
    rule = rules_of(report, "api/Startup.cs")["tenancy/TEN-1"]
    assert rule["level"] == "module:api"
    assert "tenancy/TEN-1" not in rules_of(report, "web/Page.cs")


def test_files_that_share_no_root_are_refused(run_cli, home, repository):
    guideline(home, "tenancy/high.md", "TEN-1: From the api", folder="work/api")
    startup = write(home, "work/api/Startup.cs")
    page = write(home, "work/web/Page.cs")
    (home / "elsewhere").mkdir()

    plain = run_cli("review", "rules", str(startup), str(page), cwd=home / "elsewhere")
    mixed = run_cli("review", "rules", str(startup), "README.md", cwd=repository.path)

    assert plain.code == mixed.code == 1
    assert "share no root" in plain.err
    assert "share no root" in mixed.err


@pytest.mark.parametrize("is_repository", [True, False])
def test_the_sdlc_home_is_never_read_as_rules(run_cli, home, is_repository):
    guideline(home, "tenancy/high.md", "TEN-1: From the SDLC home")
    write(home, "Billing.cs")
    if is_repository:
        git(home, "init", "--initial-branch=main")

    report = review(run_cli, home, "Billing.cs", home=home / ".sdlc")

    assert Path(report["root"]) == home.resolve()
    assert report["root_found_by"] == ("git" if is_repository else "working directory")
    assert {rule["level"] for rule in report["rules"]} == {"plugin"}


def test_documented_standards_rank_below_their_own_levels_rules_and_above_the_farther(
    run_cli, repository
):
    guideline(repository.path, "tenancy/high.md", "TEN-1: From the directory")
    guideline(repository.path, "tenancy/high.md", "TEN-1: In billing", folder="src/api")
    for name in ["CONTRIBUTING.md", "CLAUDE.md", "src/AGENTS.md", "docs/CLAUDE.md"]:
        write(repository.path, name)
    for name in ["CODING_STANDARDS.md", ".editorconfig"]:
        write(repository.path, f"src/api/{name}")
    write(repository.path, "src/api/Startup.cs")
    write(repository.path, "Program.cs")

    report = review(run_cli, repository.path, "src/api/Startup.cs", "Program.cs")

    assert [
        (entry["place"], entry["level"], entry["kind"], entry["source"])
        for entry in group_of(report, "src/api/Startup.cs")["precedence"]
    ] == [
        (1, "module:src/api", "rules", "src/api/.sdlc/code-review/guidelines"),
        (2, "module:src/api", "standard", "src/api/CODING_STANDARDS.md"),
        (2, "module:src/api", "standard", "src/api/.editorconfig"),
        (3, "module:src", "standard", "src/AGENTS.md"),
        (4, "directory", "rules", ".sdlc/code-review/guidelines"),
        (5, "directory", "standard", "CLAUDE.md"),
        (5, "directory", "standard", "CONTRIBUTING.md"),
        (6, "plugin", "rules", PLUGIN_GUIDELINES.as_posix()),
    ]
    assert [
        entry["source"] for entry in group_of(report, "Program.cs")["precedence"]
    ] == [
        ".sdlc/code-review/guidelines",
        "CLAUDE.md",
        "CONTRIBUTING.md",
        PLUGIN_GUIDELINES.as_posix(),
    ]


def standards_of(report, name):
    return [
        (entry["level"], entry["source"])
        for entry in group_of(report, name)["precedence"]
        if entry["kind"] == "standard"
    ]


def test_standards_in_a_tools_folder_apply_from_the_folder_that_holds_it(
    run_cli, repository
):
    for name in [
        "CLAUDE.md",
        ".claude/CLAUDE.md",
        ".github/CONTRIBUTING.md",
        ".github/AGENTS.md",
        "src/api/.claude/CLAUDE.md",
    ]:
        write(repository.path, name)
    names = ["src/api/Startup.cs", ".github/build.py", ".claude/hook.py"]
    for name in names:
        write(repository.path, name)

    report = review(run_cli, repository.path, *names)

    in_directory = [
        ("directory", "CLAUDE.md"),
        ("directory", ".claude/CLAUDE.md"),
        ("directory", ".github/CONTRIBUTING.md"),
    ]
    assert {name: standards_of(report, name) for name in names} == {
        "src/api/Startup.cs": [
            ("module:src/api", "src/api/.claude/CLAUDE.md"),
            *in_directory,
        ],
        ".github/build.py": [("module:.github", ".github/AGENTS.md"), *in_directory],
        ".claude/hook.py": in_directory,
    }


@pytest.mark.parametrize("is_repository", [True, False])
def test_the_developers_own_claude_file_is_no_standard(run_cli, home, is_repository):
    write(home, ".claude/CLAUDE.md")
    write(home, ".claude/.claude/CLAUDE.md")
    write(home, ".claude/hook.py")
    write(home, "Billing.cs")
    if is_repository:
        git(home / ".claude", "init", "--initial-branch=main")

    in_home = review(run_cli, home, "Billing.cs")
    in_claude = review(run_cli, home / ".claude", "hook.py")

    assert standards_of(in_home, "Billing.cs") == []
    assert standards_of(in_claude, "hook.py") == [("directory", ".claude/CLAUDE.md")]


def test_a_change_to_the_developers_own_claude_file_is_not_listed(run_cli, home):
    folder = home / ".claude"
    write(folder, "CLAUDE.md")
    write(folder, "hook.py")
    git(folder, "init", "--initial-branch=main")
    git(folder, "config", "user.name", "Test")
    git(folder, "config", "user.email", "test@example.com")
    git(folder, "add", ".")
    git(folder, "commit", "-m", "target")
    write(folder, "CLAUDE.md", "Changed.\n")
    write(folder, "AGENTS.md")

    report = review(run_cli, folder, "--at", "HEAD", "hook.py")

    assert standards_of(report, "hook.py") == []
    assert report["at"]["differs"] == [{"file": "AGENTS.md", "change": "added"}]


def test_at_a_commit_the_rules_are_its_own_and_what_differs_from_it_is_listed(
    run_cli, repository
):
    folder = ".sdlc/code-review/guidelines"
    guideline(repository.path, "tenancy/high.md", "TEN-1: Café queries name a tenant")
    guideline(repository.path, "naming/low.md", "NAM-9: Unchanged")
    write(repository.path, "CLAUDE.md", "Rules in prose.\n")
    write(repository.path, "src/api/Startup.cs")
    repository.git("add", ".")
    repository.git("commit", "-m", "target")
    target = repository.git("rev-parse", "HEAD")
    guideline(repository.path, "tenancy/high.md", "TEN-1: Loosened")
    guideline(
        repository.path,
        "csharp/low.md",
        "AsyncLambdaAsAction: Re-graded",
        folder="src/api",
    )
    repository.git("add", ".")
    repository.git("commit", "-m", "change")
    (repository.path / "CLAUDE.md").unlink()
    write(repository.path, "AGENTS.md")
    turn_off(repository.path, "general", "UntrustedInput: Not wanted")

    report = review(run_cli, repository.path, "--at", "HEAD~1", "src/api/Startup.cs")

    rules = rules_of(report, "src/api/Startup.cs")
    assert rules["tenancy/TEN-1"]["title"] == "Café queries name a tenant"
    assert rules["csharp/AsyncLambdaAsAction"]["level"] == "plugin"
    assert "general/UntrustedInput" in rules
    assert report["off"] == []
    assert [
        entry["source"]
        for entry in group_of(report, "src/api/Startup.cs")["precedence"][:2]
    ] == [folder, "CLAUDE.md"]
    assert report["at"] == {
        "commit": target,
        "differs": [
            {"file": f"{folder}/general/off.md", "change": "added"},
            {"file": f"{folder}/tenancy/high.md", "change": "modified"},
            {"file": "AGENTS.md", "change": "added"},
            {"file": "CLAUDE.md", "change": "deleted"},
            {"file": f"src/api/{folder}/csharp/low.md", "change": "added"},
        ],
    }


def test_at_a_commit_a_path_only_it_has_gets_the_rules_that_cover_it_there(
    run_cli, repository
):
    guideline(
        repository.path, "tenancy/high.md", "TEN-1: In billing", folder="src/billing"
    )
    write(repository.path, "src/billing/Invoice.cs")
    write(repository.path, "src/billing/deep/Line.cs")
    repository.git("add", ".")
    repository.git("commit", "-m", "target")
    repository.git("mv", "src/billing", "src/pay")
    repository.git("commit", "-m", "rename")
    moved = ["src/pay/Invoice.cs", "src/billing/Invoice.cs"]

    report = review(run_cli, repository.path, "--at", "HEAD~1", *moved)

    assert "tenancy/TEN-1" not in rules_of(report, "src/pay/Invoice.cs")
    old = rules_of(report, "src/billing/Invoice.cs")["tenancy/TEN-1"]
    assert old["level"] == "module:src/billing"

    folder = review(run_cli, repository.path, "--at", "HEAD~1", "src/billing/deep")
    assert [group["files"] for group in folder["groups"]] == [
        ["src/billing/deep/Line.cs"]
    ]

    in_neither = run_cli(
        *("review", "rules", "--at", "HEAD~1", *moved, "src/billing/Gone.cs"),
        cwd=repository.path,
    )
    without_at = run_cli("review", "rules", *moved, cwd=repository.path)
    assert in_neither.code == without_at.code == 1
    assert "no such file or folder: src/billing/Gone.cs" in in_neither.err
    assert "no such file or folder: src/billing/Invoice.cs" in without_at.err


def test_a_commit_that_cannot_be_read_is_an_error(run_cli, home, repository):
    write(home, "work/Billing.cs")

    unknown = run_cli(
        "review", "rules", "--at", "no-such-ref", "README.md", cwd=repository.path
    )
    empty = run_cli("review", "rules", "--at", "", "README.md", cwd=repository.path)
    outside = run_cli(
        "review", "rules", "--at", "main", "Billing.cs", cwd=home / "work"
    )

    assert unknown.code == empty.code == outside.code == 1
    assert "no-such-ref" in unknown.err
    assert "is not a commit" in empty.err
    assert "git repository" in outside.err


@pytest.mark.skipif(os.name != "nt", reason="only Windows looks for a program here")
def test_a_git_in_the_reviewed_directory_is_never_run(run_cli, repository, monkeypatch):
    monkeypatch.delenv("NoDefaultCurrentDirectoryInExePath", raising=False)
    not_git = Path(os.environ["SystemRoot"], "System32", "where.exe")
    shutil.copy(not_git, repository.path / "git.exe")

    report = review(run_cli, repository.path, "--at", "HEAD", "README.md")

    assert report["root_found_by"] == "git"
