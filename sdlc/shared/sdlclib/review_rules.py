"""
`review rules`: which review rules apply to each reviewed file, and why.

A rule is a `## CODE: title` section of `{topic}/{severity}.md` in a guidelines
folder. Resolving them is mechanical and must come out the same on every run
(ADR 0003), so it lives here; whether the code follows a rule is the reviewer's
to judge.
"""

import os
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from functools import cache
from itertools import takewhile
from pathlib import Path, PurePosixPath

from . import guard, paths, process
from .errors import SdlcError

PLUGIN_GUIDELINES = (
    Path(__file__).resolve().parents[2] / "skills" / "code-review" / "guidelines"
)
PLUGIN_LEVEL = "plugin"
DIRECTORY_LEVEL = "directory"
# The root itself, among folders written relative to it.
ROOT_FOLDER = PurePosixPath(".")
RULES_FOLDER = PurePosixPath(".sdlc", "code-review", "guidelines")

# The most severe first, the order rules are read and reported in.
SEVERITIES = ("critical", "high", "medium", "low")
RULE_FILES = tuple(f"{severity}.md" for severity in SEVERITIES)

RULE_HEADING = re.compile(r"##[ \t]+(?P<heading>.+?)[ \t]*$")
CODE = r"[A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*"
CODED_HEADING = re.compile(rf"(?P<code>{CODE}):[ \t]+(?P<title>.+)")
OFF_FILE = "off.md"

# Files where a directory writes its conventions down as prose, which has no codes
# to match: they are listed with their place, and the reviewer reads them.
STANDARD_FILES = (
    "CLAUDE.md",
    ".claude/CLAUDE.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    ".github/CONTRIBUTING.md",
    "CODING_STANDARDS.md",
    ".editorconfig",
)
STANDARD_NAMES = {PurePosixPath(file).name for file in STANDARD_FILES}

OFF_ITEM = re.compile(r"[-*+][ \t]+(?P<item>.+)")
OFF_ENTRY = re.compile(rf"(?P<code>{CODE})(?::[ \t]*(?P<reason>.*))?")
SECTION_END = re.compile(r"##?[ \t]")
FENCE = re.compile(r"[ \t]*(?P<fence>`{3,}|~{3,})(?P<info>[^`]*)$")

# Git's one-letter statuses; any other is a change of a file both sides have.
CHANGES = {"A": "added", "D": "deleted"}

# A topic with one of these names applies only to files in that language; any
# other topic applies to every file.
LANGUAGE_EXTENSIONS = {
    "bicep": (".bicep",),
    "c": (".c", ".h"),
    "cpp": (".cc", ".cpp", ".cxx", ".hh", ".hpp", ".hxx"),
    "csharp": (".cs", ".cshtml", ".csx", ".razor"),
    "css": (".css", ".less", ".sass", ".scss"),
    "dart": (".dart",),
    "elixir": (".ex", ".exs"),
    "fsharp": (".fs", ".fsi", ".fsx"),
    "go": (".go",),
    "html": (".htm", ".html"),
    "java": (".java",),
    "javascript": (".cjs", ".js", ".jsx", ".mjs"),
    "json": (".json", ".jsonc"),
    "kotlin": (".kt", ".kts"),
    "lua": (".lua",),
    "markdown": (".md", ".mdx"),
    "php": (".php",),
    "powershell": (".ps1", ".psd1", ".psm1"),
    "python": (".py", ".pyi"),
    "r": (".r",),
    "ruby": (".rb",),
    "rust": (".rs",),
    "scala": (".sc", ".scala"),
    "shell": (".bash", ".sh", ".zsh"),
    "sql": (".sql",),
    "svelte": (".svelte",),
    "swift": (".swift",),
    "terraform": (".tf", ".tfvars"),
    "typescript": (".cts", ".mts", ".ts", ".tsx"),
    "vue": (".vue",),
    "xml": (".xml",),
    "yaml": (".yaml", ".yml"),
}
LANGUAGE_OF = {
    extension: language
    for language, extensions in LANGUAGE_EXTENSIONS.items()
    for extension in extensions
}


@dataclass(frozen=True)
class MarkdownLine:
    number: int
    text: str
    is_fenced: bool


@dataclass(frozen=True)
class Rule:
    topic: str
    code: str
    severity: str
    title: str
    text: str
    level: str
    source: str

    @property
    def key(self) -> tuple[str, str]:
        return self.topic, self.code

    @property
    def id(self) -> str:
        return f"{self.topic}/{self.code}@{self.level}"

    @property
    def origin(self) -> dict[str, str]:
        return {"level": self.level, "severity": self.severity, "source": self.source}


@dataclass(frozen=True)
class OffEntry:
    """A rule one level's `off.md` turns off."""

    topic: str
    code: str
    reason: str
    level: str
    source: str
    line: int

    @property
    def key(self) -> tuple[str, str]:
        return self.topic, self.code

    @property
    def id(self) -> str:
        return f"{self.topic}/{self.code}@{self.level}"


@dataclass(frozen=True)
class Skipped:
    """Something written in a guidelines folder that the resolver did not apply."""

    file: str
    line: int | None
    reason: str


@dataclass
class Level:
    """What one folder says: its guidelines, where it has any, and its documented standards."""

    name: str
    guidelines: str | None = None
    standards: list[str] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    off: list[OffEntry] = field(default_factory=list)
    skipped: list[Skipped] = field(default_factory=list)


@dataclass
class Resolution:
    """What a chain of levels comes to, for every topic."""

    # The nearest definition of each rule, those turned off included.
    defined: dict[tuple[str, str], Rule] = field(default_factory=dict)
    off: dict[tuple[str, str], OffEntry] = field(default_factory=dict)
    # Each rule that wins over farther ones, with those, the nearest first.
    replaced: dict[Rule, list[Rule]] = field(default_factory=dict)
    skipped: list[Skipped] = field(default_factory=list)

    @property
    def topics(self) -> set[str]:
        return {topic for topic, _ in self.defined}


@dataclass
class Group:
    """Reviewed files the same rules apply to."""

    language: str | None
    # Farthest first.
    levels: list[Level]
    resolution: Resolution
    files: list[str] = field(default_factory=list)

    @property
    def rules(self) -> list[Rule]:
        return [
            rule
            for key, rule in self.resolution.defined.items()
            if key not in self.resolution.off and applies(rule.topic, self.language)
        ]

    @property
    def off(self) -> list[OffEntry]:
        return [
            entry
            for entry in self.resolution.off.values()
            if applies(entry.topic, self.language)
        ]

    @property
    def precedence(self) -> list[dict[str, object]]:
        """The rules and standards that cover the files, the ones that win first."""
        ranked = []
        for level in reversed(self.levels):
            if level.guidelines:
                ranked.append((level.name, "rules", [level.guidelines]))
            if level.standards:
                ranked.append((level.name, "standard", level.standards))
        return [
            {"place": place, "level": level, "kind": kind, "source": source}
            for place, (level, kind, sources) in enumerate(ranked, start=1)
            for source in sources
        ]


def git_output(directory: Path, *args: str) -> bytes:
    """Git's output as bytes: a file name or a file need not be UTF-8, and `guard.git` strips it."""
    result = process.run([guard.git_program(), *args], cwd=directory)
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise SdlcError(f"git {args[0]} failed: {message}")
    return result.stdout


def language_of(file: Path) -> str | None:
    return LANGUAGE_OF.get(file.suffix.lower())


def markdown_lines(text: str) -> tuple[list[MarkdownLine], int | None]:
    """The lines, a code fence's own marks among the fenced, and where a fence that never closes opens."""
    lines = []
    fence = ""
    opened_at = None
    for number, line in enumerate(text.splitlines(), start=1):
        mark = FENCE.match(line)
        lines.append(MarkdownLine(number, line, bool(fence or mark)))
        if not mark:
            continue
        if not fence:
            fence, opened_at = mark["fence"], number
        elif mark["fence"].startswith(fence) and not mark["info"].strip():
            fence, opened_at = "", None
    return lines, opened_at


def sections(lines: list[MarkdownLine]) -> list[tuple[int, str, str]]:
    """Each `##` section as its line number, heading and body."""
    found: list[tuple[int, str, list[str]]] = []
    is_open = False
    for line in lines:
        if not line.is_fenced and SECTION_END.match(line.text):
            heading = RULE_HEADING.match(line.text)
            is_open = heading is not None
            if heading:
                found.append((line.number, heading["heading"], []))
        elif is_open:
            found[-1][2].append(line.text)
    return [
        (number, heading, "\n".join(body).strip()) for number, heading, body in found
    ]


def is_markdown(file: str) -> bool:
    return file.lower().endswith(".md")


class WorkingTree:
    """Rules and standards as they are on disk."""

    def __init__(self, root: Path):
        self.root = root

    def markdown_files(self, folder: PurePosixPath) -> list[PurePosixPath]:
        """Every Markdown file under a folder, relative to it."""
        start = self.root / folder
        return [
            PurePosixPath(path.relative_to(start).as_posix())
            for path in start.rglob("*")
            if is_markdown(path.name) and path.is_file()
        ]

    def holds(self, file: PurePosixPath) -> bool:
        return (self.root / file).is_file()

    def read(self, file: PurePosixPath) -> bytes:
        return (self.root / file).read_bytes()


class Commit:
    """Rules and standards as one commit has them, read with no checkout."""

    def __init__(self, root: Path, revision: str):
        self.root = root
        code, self.sha = guard.git(
            root, "rev-parse", "--verify", "--quiet", f"{revision}^{{commit}}"
        )
        if code != 0:
            raise SdlcError(f"`{revision}` is not a commit of the repository at {root}")
        self.names = names_in(
            git_output(root, "ls-tree", "-r", "-z", "--name-only", self.sha)
        )
        self.files = {
            name for name in self.names if is_rule_source(PurePosixPath(name))
        }

    def files_in(self, path: Path) -> list[Path]:
        """The files a path names here, a folder standing for the files in it."""
        name = path.relative_to(self.root).as_posix()
        return [
            self.root / file
            for file in self.names
            if file == name or file.startswith(f"{name}/")
        ]

    def markdown_files(self, folder: PurePosixPath) -> list[PurePosixPath]:
        prefix = f"{folder}/"
        return [
            PurePosixPath(name.removeprefix(prefix))
            for name in self.files
            if name.startswith(prefix) and is_markdown(name)
        ]

    def holds(self, file: PurePosixPath) -> bool:
        return str(file) in self.files

    def read(self, file: PurePosixPath) -> bytes:
        return git_output(self.root, "cat-file", "blob", f"{self.sha}:{file}")

    def differences(self) -> list[dict[str, str]]:
        """The rule files and documented standards that are not the same in the working tree."""
        fields = names_in(
            git_output(
                self.root,
                *("diff", "--name-status", "--no-renames", "--no-relative", "-z"),
                self.sha,
            )
        )
        changes = {
            name: CHANGES.get(status, "modified")
            for status, name in zip(fields[::2], fields[1::2], strict=True)
        }
        untracked = git_output(
            self.root, "ls-files", "-z", "--others", "--exclude-standard"
        )
        changes |= {name: "added" for name in names_in(untracked)}
        return [
            {"file": name, "change": changes[name]}
            for name in sorted(changes)
            if is_rule_source(PurePosixPath(name)) and not is_personal(self.root / name)
        ]


@cache
def commit_at(root: Path, revision: str) -> Commit:
    return Commit(root, revision)


def names_in(output: bytes) -> list[str]:
    """The entries of git's `-z` output."""
    return [os.fsdecode(name) for name in output.split(b"\0") if name]


def is_rule_source(file: PurePosixPath) -> bool:
    """Whether a file holds rules, or is a documented standard."""
    in_guidelines = f"/{RULES_FOLDER}/" in f"/{file}"
    return file.name in STANDARD_NAMES or (in_guidelines and is_markdown(file.name))


def is_personal(file: Path) -> bool:
    """Global agent preferences do not define project review standards."""
    home = Path.home()
    codex = Path(os.environ.get("CODEX_HOME") or home / ".codex")
    return file.resolve() in {
        (home / ".claude/CLAUDE.md").resolve(),
        (codex / "AGENTS.md").resolve(),
        (home / ".gemini/config/AGENTS.md").resolve(),
    }


def reading_order(path: PurePosixPath) -> tuple[str, int, str]:
    """By topic, the most severe file first, so a code used twice keeps its most severe rule."""
    names = [*RULE_FILES, OFF_FILE]
    position = names.index(path.name) if path.name in names else len(names)
    return path.parent.as_posix(), position, path.name


def load_level(
    name: str, tree: WorkingTree | Commit, guidelines: PurePosixPath
) -> Level:
    files = tree.markdown_files(guidelines)
    level = Level(name, str(guidelines) if files else None)
    for file in sorted(files, key=reading_order):
        source = str(guidelines / file)
        is_known = file.name in RULE_FILES or file.name == OFF_FILE
        if not is_known or len(file.parts) != 2:
            reason = (
                f"a rules file is {{topic}}/ and {', '.join(RULE_FILES)} or {OFF_FILE}"
            )
            level.skipped.append(Skipped(source, None, reason))
            continue
        topic = file.parent.name.lower()
        text = tree.read(guidelines / file).decode("utf-8-sig", errors="replace")
        lines, unclosed_at = markdown_lines(text)
        if unclosed_at:
            reason = (
                "the code fence never closes, so no rule or entry after it was read"
            )
            level.skipped.append(Skipped(source, unclosed_at, reason))
        if file.name == OFF_FILE:
            read_off_file(level, topic, source, lines)
        else:
            read_rule_file(level, topic, file.stem, source, lines)
    return level


def read_rule_file(
    level: Level, topic: str, severity: str, source: str, lines: list[MarkdownLine]
) -> None:
    found = sections(lines)
    if not found:
        reason = "the file holds no `## CODE: title`"
        level.skipped.append(Skipped(source, None, reason))
    used = {rule.code: rule.source for rule in level.rules if rule.topic == topic}
    for line, heading, body in found:
        coded = CODED_HEADING.fullmatch(heading)
        if not coded:
            reason = f"the heading '{heading}' has no code, as `## CODE: title`"
            level.skipped.append(Skipped(source, line, reason))
            continue
        code = coded["code"]
        if code in used:
            reason = f"{code} is already used in `{topic}` by {used[code]}"
            level.skipped.append(Skipped(source, line, reason))
            continue
        used[code] = source
        level.rules.append(
            Rule(topic, code, severity, coded["title"], body, level.name, source)
        )


def off_items(lines: list[MarkdownLine]) -> list[tuple[int, str]]:
    """Each top-level list item with its line number, the lines indented under it joined to it."""
    items: list[tuple[int, str]] = []
    is_open = False
    for line in lines:
        item = None if line.is_fenced else OFF_ITEM.match(line.text)
        if item:
            items.append((line.number, item["item"].strip()))
            is_open = True
        elif is_open and line.text.strip() and line.text[0].isspace():
            start, so_far = items[-1]
            items[-1] = (start, f"{so_far} {line.text.strip()}")
        else:
            is_open = False
    return items


def read_off_file(
    level: Level, topic: str, source: str, lines: list[MarkdownLine]
) -> None:
    items = off_items(lines)
    if not items:
        reason = "the file holds no `- CODE: reason`"
        level.skipped.append(Skipped(source, None, reason))
    for line, item in items:
        entry = OFF_ENTRY.fullmatch(item)
        if not entry:
            reason = "the entry does not start with a rule's code, as `- CODE: reason`"
            level.skipped.append(Skipped(source, line, reason))
            continue
        code, why = entry["code"], entry["reason"]
        if not why:
            reason = f"{code} is turned off with no reason, so it still applies"
            level.skipped.append(Skipped(source, line, reason))
            continue
        level.off.append(OffEntry(topic, code, why, level.name, source, line))


def resolve_levels(levels: list[Level]) -> Resolution:
    """
    The levels, farthest first, into the rules that win: the nearest one of each
    topic and code. An `off.md` turns off what its own level and the farther ones
    define, until a nearer level defines the rule again.
    """
    resolution = Resolution()
    for level in levels:
        resolution.skipped += level.skipped
        for rule in level.rules:
            farther = resolution.defined.get(rule.key)
            if farther:
                resolution.replaced[rule] = [
                    farther,
                    *resolution.replaced.get(farther, []),
                ]
            resolution.defined[rule.key] = rule
            resolution.off.pop(rule.key, None)
        for entry in level.off:
            if entry.key in resolution.defined:
                resolution.off[entry.key] = entry
                continue
            reason = (
                f"{entry.code} is no rule of `{entry.topic}` "
                "at this level or a farther one"
            )
            resolution.skipped.append(Skipped(entry.source, entry.line, reason))
    return resolution


def reviewed_files(targets: list[str], cwd: Path, revision: str | None) -> list[Path]:
    """
    Every file the paths name, a folder standing for the files in it that git
    does not ignore. One not on disk may name files of the revision.
    """
    missing = []
    files: set[Path] = set()
    for target in targets:
        path = cwd / target
        # The parent alone is resolved: a link belongs to the folder it sits in.
        path = path.resolve() if path.is_dir() else path.parent.resolve() / path.name
        if path.is_dir():
            files.update(files_in(path))
        elif path.exists():
            files.add(path)
        elif revision is not None and (found := files_at(path, revision)):
            files.update(found)
        else:
            missing.append(target)
    if missing:
        raise SdlcError(
            f"no such file or folder: {', '.join(missing)}",
            hint="Leave out a file the change deletes.",
        )
    return sorted(files)


def files_at(path: Path, revision: str) -> list[Path]:
    root = git_root(path.parent)
    return commit_at(root, revision).files_in(path) if root else []


def files_in(folder: Path) -> list[Path]:
    if git_root(folder):
        listed = git_output(
            folder, "ls-files", "-z", "--cached", "--others", "--exclude-standard"
        )
        found = [folder / name for name in names_in(listed)]
        return [path for path in found if path.is_file()]

    found = []
    for parent, folders, names in os.walk(folder):
        # No ignore file says what is not source here; a dot folder holds a tool's own data.
        folders[:] = [name for name in folders if not name.startswith(".")]
        found += [Path(parent, name) for name in names]
    return found


@cache
def git_root(folder: Path) -> Path | None:
    for above in (folder, *folder.parents):
        if (above / ".git").exists():
            code, out = guard.git(above, "rev-parse", "--show-toplevel")
            if code != 0:
                raise SdlcError(f"git cannot read the repository at {above}: {out}")
            return Path(out).resolve()
    return None


def holds_sdlc_home(folder: Path) -> bool:
    """Whether a folder's `.sdlc` is the SDLC home, which is never read as rules."""
    homes = (Path.home() / ".sdlc", paths.sdlc_home())
    return (folder / RULES_FOLDER.parts[0]).resolve() in [
        home.resolve() for home in homes
    ]


def below_home(folder: Path) -> list[Path]:
    """A folder and those above it, stopping before the home folder."""
    home = Path.home().resolve()
    return list(takewhile(lambda above: above != home, (folder, *folder.parents)))


def find_root(files: list[Path], cwd: Path) -> tuple[Path, str]:
    """The folder whose rules are the directory's, and how it was found."""
    no_shared_root = SdlcError(
        "the files share no root, so one set of rules cannot cover them",
        hint="Run it for each repository or folder on its own, "
        "or from a folder that holds them all.",
    )
    parents = {file.parent for file in files}
    repositories = {git_root(parent) for parent in parents}
    if len(repositories) > 1:
        raise no_shared_root
    repository = repositories.pop()
    if repository:
        return repository, "git"

    def holds_all(folder: Path) -> bool:
        return all(parent.is_relative_to(folder) for parent in parents)

    holding = {
        folder
        for parent in parents
        for folder in below_home(parent)
        if (folder / RULES_FOLDER.parent).is_dir() and not holds_sdlc_home(folder)
    }
    shared = [folder for folder in holding if holds_all(folder)]
    if shared:
        return min(shared, key=lambda folder: len(folder.parts)), "rules folder"
    cwd = cwd.resolve()
    if holding and not holds_all(cwd):
        raise no_shared_root
    return cwd, "working directory"


def applies(topic: str, language: str | None) -> bool:
    return topic not in LANGUAGE_EXTENSIONS or topic == language


def level_name(folder: PurePosixPath) -> str:
    return DIRECTORY_LEVEL if folder == ROOT_FOLDER else f"module:{folder}"


class Levels:
    """The levels of one root, each folder read once however many files it covers."""

    def __init__(self, tree: WorkingTree | Commit):
        self.tree = tree
        # The plugin's own rules come from disk whichever commit the others come from.
        self.plugin = load_level(
            PLUGIN_LEVEL,
            WorkingTree(PLUGIN_GUIDELINES),
            PurePosixPath(PLUGIN_GUIDELINES.as_posix()),
        )
        self.by_folder: dict[PurePosixPath, Level | None] = {}
        self.resolutions: dict[tuple[str, ...], Resolution] = {}

    def at(self, folder: PurePosixPath) -> Level | None:
        if folder not in self.by_folder:
            name = level_name(folder)
            level = (
                Level(name)
                if holds_sdlc_home(self.tree.root / folder)
                else load_level(name, self.tree, folder / RULES_FOLDER)
            )
            level.standards = [
                str(folder / file)
                for file in STANDARD_FILES
                if self.tree.holds(folder / file)
                # The level above has it already, as `.claude/CLAUDE.md`.
                and f"{folder.name}/{file}" not in STANDARD_FILES
                and not is_personal(self.tree.root / folder / file)
            ]
            is_level = level.guidelines or level.standards
            self.by_folder[folder] = level if is_level else None
        return self.by_folder[folder]

    def covering(self, path: Path) -> list[Level]:
        """The levels that apply to a file, farthest first: the plugin's alone outside the root."""
        root = self.tree.root
        if not path.is_relative_to(root):
            return [self.plugin]
        folders = PurePosixPath(path.relative_to(root).as_posix()).parents
        found = [self.at(folder) for folder in reversed(folders)]
        return [self.plugin, *(level for level in found if level)]

    def resolve(self, levels: list[Level]) -> Resolution:
        names = tuple(level.name for level in levels)
        if names not in self.resolutions:
            self.resolutions[names] = resolve_levels(levels)
        return self.resolutions[names]


def rule_report(rule: Rule) -> dict[str, object]:
    return {"id": rule.id, **asdict(rule)}


def off_report(entry: OffEntry, rule: Rule) -> dict[str, object]:
    return {
        "id": entry.id,
        "topic": entry.topic,
        "code": entry.code,
        "title": rule.title,
        "severity": rule.severity,
        "level": entry.level,
        "source": entry.source,
        "reason": entry.reason,
    }


def override_report(rule: Rule, replaced: list[Rule]) -> dict[str, object]:
    return {
        "topic": rule.topic,
        "code": rule.code,
        **rule.origin,
        "replaces": [farther.origin for farther in replaced],
    }


def rules(
    targets: list[str],
    cwd: Path,
    *,
    revision: str | None = None,
) -> Mapping[str, object]:
    files = reviewed_files(targets, cwd, revision)
    if not files:
        raise SdlcError("there is no file to review in the paths given")
    root, root_found_by = find_root(files, cwd)
    if revision is not None and not git_root(root):
        raise SdlcError(f"--at reads a commit, and {root} is not in a git repository")
    commit = commit_at(root, revision) if revision is not None else None
    levels = Levels(commit or WorkingTree(root))

    grouped: dict[tuple[tuple[str, ...], str | None], Group] = {}
    for path in files:
        covering = levels.covering(path)
        language = language_of(path)
        group = grouped.setdefault(
            (tuple(level.name for level in covering), language),
            Group(language, covering, levels.resolve(covering)),
        )
        name = path.relative_to(root) if path.is_relative_to(root) else path
        group.files.append(name.as_posix())

    groups = list(grouped.values())
    applied = {rule.id: rule for group in groups for rule in group.rules}
    replaced = {
        rule: group.resolution.replaced[rule]
        for group in groups
        for rule in group.rules
        if rule in group.resolution.replaced
    }
    turned_off = {
        entry: group.resolution.defined[entry.key]
        for group in groups
        for entry in group.off
    }
    skipped = sorted(
        {entry for group in groups for entry in group.resolution.skipped},
        key=lambda entry: (entry.file, entry.line or 0, entry.reason),
    )
    return {
        "root": root.as_posix(),
        "root_found_by": root_found_by,
        "at": {"commit": commit.sha, "differs": commit.differences()}
        if commit
        else None,
        "groups": [
            {
                "files": group.files,
                "language": group.language,
                "rules": [rule.id for rule in group.rules],
                "off": [entry.id for entry in group.off],
                "precedence": group.precedence,
            }
            for group in groups
        ],
        "rules": [rule_report(rule) for rule in applied.values()],
        "overrides": [
            override_report(rule, farther) for rule, farther in replaced.items()
        ],
        "off": [off_report(entry, rule) for entry, rule in turned_off.items()],
        "skipped": [asdict(entry) for entry in skipped],
        "languages_without_topic": sorted(
            {
                group.language
                for group in groups
                if group.language and group.language not in group.resolution.topics
            }
        ),
    }
