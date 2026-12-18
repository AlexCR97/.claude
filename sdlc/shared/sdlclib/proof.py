"""
A ticket's proof comments: the ones `/sdlc:prove` posted, one per proof run.

The marker is defined in `proofs.md`. As a journal entry's, it is read
tolerantly of the whitespace a source may add around it, but must be the
comment's whole first line: a comment that merely quotes one is a human's.
"""

import re
from pathlib import Path
from typing import TypedDict

from .journal import Comment, Mirrored

MARKER = re.compile(r"sdlc-proof `(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z)`")
DETAILS = re.compile(
    r"<details>\s*<summary>(?P<summary>.*?)</summary>\s*(?P<content>.*?)\s*</details>",
    re.DOTALL,
)
# A Markdown image whose target is a path, not a URL: one `proof post` attaches.
IMAGE = re.compile(
    r"!\[(?P<alt>[^\]]*)\]\((?P<target>(?![a-zA-Z][\w+.-]*:)[^)\s]+)\)"
)


class Proof(TypedDict):
    name: str
    proof: str


class Compared(TypedDict):
    upstream: list[str]
    unmirrored: list[str]


def parse_text(text: str) -> Proof | None:
    text = (text or "").replace("\r\n", "\n").lstrip("\ufeff \t\n")
    first, _, rest = text.partition("\n")
    match = MARKER.fullmatch(first.strip())
    if not match:
        return None
    return Proof(name=f"{match.group(1)}.md", proof=rest.lstrip("\n").rstrip() + "\n")


def parse(comment: Comment) -> Proof | None:
    return parse_text(comment["text"])


def proofs(comments: list[Comment]) -> list[Proof]:
    """Every proof upstream, oldest first; a name posted twice counts once, as first posted."""
    found: dict[str, Proof] = {}
    for comment in comments:
        proof = parse(comment)
        if proof:
            found.setdefault(proof["name"], proof)
    return [found[name] for name in sorted(found)]


def compare(comments: list[Comment], proofs_dir: Path) -> Compared:
    names = [proof["name"] for proof in proofs(comments)]
    return {
        "upstream": names,
        "unmirrored": [name for name in names if not (proofs_dir / name).exists()],
    }


def retarget(body: str, targets: dict[str, str]) -> str:
    """The body with each image whose reference `targets` names pointing at its new target."""
    return IMAGE.sub(
        lambda match: f"![{match['alt']}]({targets[match['target']]})"
        if match["target"] in targets
        else match[0],
        body,
    )


def mirror(comments: list[Comment], proofs_dir: Path) -> Mirrored:
    written: list[str] = []
    kept: list[str] = []
    for proof in proofs(comments):
        path = proofs_dir / proof["name"]
        if path.exists():
            kept.append(proof["name"])
            continue
        proofs_dir.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as file:
            file.write(proof["proof"])
        written.append(proof["name"])
    return {"written": written, "kept": kept}


def text_only(body: str, images: list[dict], reason: str) -> str:
    """
    The proof with each attached image replaced by a line naming it, and one closing note saying why.

    A proof that cannot carry its images is still posted: the reviewer reads
    the callouts, and the note says how to get the images next time.
    """
    left_out = {image["reference"]: image for image in images}

    def line(match: re.Match) -> str:
        image = left_out.get(match["target"])
        if image is None:
            return match[0]
        label = f"{image['alt']} (`{image['name']}`)" if image["alt"] else f"`{image['name']}`"
        return f"_Image left out: {label}._"

    replaced = IMAGE.sub(line, body).rstrip("\n") + "\n"
    return f"{replaced}\n_Images were left out: {reason}._\n"


def details_as_heading(body: str) -> str:
    """Each `<details>` block as a `####` heading over its content, for a tracker that may not render `<details>`."""
    return DETAILS.sub(lambda match: f"#### {match['summary'].strip()}\n\n{match['content']}", body)


def record_image(attachment: dict) -> str:
    """
    Record a proof's image without downloading it.

    The proof comment shows it, and every proof run would otherwise fill
    `raw/` with screenshots.
    """
    attachment.update(local_filename=None, not_downloaded="a proof's image")
    return "recorded"
