"""Reaching what upstream published: the commit a release tag names, that commit's tree, and release assets.

The build reads two things of upstream's: the source at the commit
`upstream-commit` pins, and the ARM64 archive whose checksum `bootstrap-sha256`
pins. Both are checked against the pin before anything reads them, so neither a
moved tag nor a replaced asset reaches a build.
"""

from __future__ import annotations

import urllib.error
import urllib.request
from pathlib import Path

from .gitcmd import GitError, git_output
from .release import COMMIT_PATTERN
from .run import run
from .take import take_literal, take_while

HEX = frozenset("0123456789abcdef")
TAG_PREFIX = "refs/tags/"
PEELED_SUFFIX = "^{}"


class UpstreamError(Exception):
    """A tag upstream does not have, an asset it does not serve, or one that is not what was pinned."""


def commit_named(listing: str, ref: str) -> str | None:
    """The commit `git ls-remote` lists for exactly `ref`, or nothing.

    Each line of the listing reads `<commit id><tab><ref>`, and a ref is a
    match only when it is the whole of the rest of the line.
    """
    for line in listing.splitlines():
        digest = take_while(line, HEX)
        if digest is None or not COMMIT_PATTERN.fullmatch(digest[0]):
            continue
        separated = take_literal(digest[1], "\t")
        if separated is not None and separated[1] == ref:
            return digest[0]
    return None


def tag_commit(listing: str, tag: str) -> str | None:
    """The commit a tag names in a `git ls-remote` listing of it.

    A lightweight tag is listed once, naming the commit. An annotated tag is
    listed twice: as itself, naming the tag object, and with `^{}` appended,
    naming the commit the tag object points at. The second is the one wanted.
    """
    ref = f"{TAG_PREFIX}{tag}"
    return commit_named(listing, f"{ref}{PEELED_SUFFIX}") or commit_named(listing, ref)


def resolve_tag(repository: str, tag: str) -> str:
    """The commit `tag` names upstream."""
    ref = f"{TAG_PREFIX}{tag}"
    try:
        listing = git_output(["ls-remote", repository, ref, f"{ref}{PEELED_SUFFIX}"])
    except GitError as error:
        raise UpstreamError(str(error)) from error
    commit = tag_commit(listing, tag)
    if commit is None:
        raise UpstreamError(f"{repository} has no tag {tag!r}")
    return commit


def fetch_commit(repository: str, commit: str, directory: Path) -> None:
    """Fetch one commit and its tree into a new repository at `directory`, and check it out.

    Nothing before the commit comes with it, which is all a build needs.
    """
    directory.mkdir(parents=True, exist_ok=True)
    run(["git", "init", "--quiet", directory])
    run(["git", "-C", directory, "remote", "add", "origin", repository])
    run(["git", "-C", directory, "fetch", "--quiet", "--depth", "1", "--no-tags", "origin", commit])
    run(["git", "-C", directory, "-c", "advice.detachedHead=false", "checkout", "--quiet", "--detach", "FETCH_HEAD"])


def head_commit(directory: Path) -> str:
    return git_output(["rev-parse", "HEAD"], cwd=directory).strip()


def download(url: str, destination: Path) -> None:
    """Write what `url` serves to `destination`, which is left absent if the download stops."""
    partial = destination.with_name(f".{destination.name}.partial")
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url) as response, partial.open("wb") as written:  # noqa: S310
            while block := response.read(1 << 20):
                written.write(block)
    except urllib.error.HTTPError as error:
        partial.unlink(missing_ok=True)
        raise UpstreamError(f"{url} answered {error.code} {error.reason}") from error
    except urllib.error.URLError as error:
        partial.unlink(missing_ok=True)
        raise UpstreamError(f"{url} could not be reached: {error.reason}") from error
    partial.replace(destination)


def read_text(url: str) -> str:
    """What `url` serves, as text."""
    try:
        with urllib.request.urlopen(url) as response:  # noqa: S310
            body: bytes = response.read()
    except urllib.error.HTTPError as error:
        raise UpstreamError(f"{url} answered {error.code} {error.reason}") from error
    except urllib.error.URLError as error:
        raise UpstreamError(f"{url} could not be reached: {error.reason}") from error
    return body.decode("utf-8")
