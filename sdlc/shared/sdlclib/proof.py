"""
A ticket's proof comments: the ones `/sdlc:prove` posted, one per proof run.

The marker is defined in `proofs.md`, and read as `marked.py` says.
"""

import re
from pathlib import Path
from typing import TypedDict

from . import marked
from .marked import Comment, Mirrored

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
    found = marked.read(MARKER, text)
    if found is None:
        return None
    name, proof = found
    return Proof(name=f"{name}.md", proof=proof)


def parse(comment: Comment) -> Proof | None:
    return parse_text(comment["text"])


def proofs(comments: list[Comment]) -> list[Proof]:
    """Every proof upstream, oldest first; a name posted twice counts once, as first posted."""
    return marked.oldest_first(
        (proof["name"], proof) for proof in map(parse, comments) if proof
    )


def compare(comments: list[Comment], proofs_dir: Path) -> Compared:
    names = [proof["name"] for proof in proofs(comments)]
    return {"upstream": names, "unmirrored": marked.missing(names, proofs_dir)}


def retarget(body: str, targets: dict[str, str]) -> str:
    """The body with each image whose reference `targets` names pointing at its new target."""
    return IMAGE.sub(
        lambda match: f"![{match['alt']}]({targets[match['target']]})"
        if match["target"] in targets
        else match[0],
        body,
    )


def mirror(comments: list[Comment], proofs_dir: Path) -> Mirrored:
    return marked.mirror(
        ((proof["name"], proof["proof"]) for proof in proofs(comments)), proofs_dir
    )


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
