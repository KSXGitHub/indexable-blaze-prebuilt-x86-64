"""The release identifier and the pinned upstream inputs: four one-line files at the root.

A release is identified by the upstream Blaze version (`pkgver`) together with a
build revision (`pkgrel`), so that a packaging fix can be shipped for a Blaze
version that has already been released. The tag `0.20261208.0-1` is the second
build of Blaze 0.20261208.0.

Two more files pin what upstream published under that version, so that a build
reads nothing a later upstream push could change. `upstream-commit` is the full
id of the commit upstream's tag `v<pkgver>` names, and `bootstrap-sha256` is the
checksum of upstream's own ARM64 Linux archive of that version, whose `blaze`
compiles this release and whose toolchain shelf this release ships. Neither can
be checked against `pkgver` without asking upstream, which the build does when it
fetches them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

PKGVER_FILE = "pkgver"
PKGREL_FILE = "pkgrel"
UPSTREAM_COMMIT_FILE = "upstream-commit"
BOOTSTRAP_SHA256_FILE = "bootstrap-sha256"

# Blaze tags releases as `vX.Y.Z`, so `pkgver` is the same triple without the
# `v`. Restricting the shape keeps the hyphen in a tag unambiguous: everything
# before the last one is the pkgver.
PKGVER_PATTERN = re.compile(r"\A(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
PKGREL_PATTERN = re.compile(r"\A(0|[1-9][0-9]*)\Z")
COMMIT_PATTERN = re.compile(r"\A[0-9a-f]{40}\Z")
SHA256_PATTERN = re.compile(r"\A[0-9a-f]{64}\Z")


class ReleaseError(Exception):
    """A `pkgver` / `pkgrel` pair, a pinned input, or a tag, that does not hold the required shape."""


@dataclass(frozen=True)
class Release:
    """The pair that identifies one release."""

    pkgver: str
    pkgrel: str

    @property
    def tag(self) -> str:
        """The git tag, the release name, and the version part of every asset name."""
        return f"{self.pkgver}-{self.pkgrel}"

    @property
    def upstream_tag(self) -> str:
        """The tag of the Blaze source this release is built from."""
        return f"v{self.pkgver}"


@dataclass(frozen=True)
class Pins:
    """What `upstream-commit` and `bootstrap-sha256` hold."""

    upstream_commit: str
    bootstrap_sha256: str


def validate(pkgver: str, pkgrel: str) -> Release:
    """Check the two fields and pair them up."""
    if not PKGVER_PATTERN.fullmatch(pkgver):
        raise ReleaseError(f"pkgver must be X.Y.Z without leading zeroes; got {pkgver!r}")
    if not PKGREL_PATTERN.fullmatch(pkgrel):
        raise ReleaseError(f"pkgrel must be a non-negative integer without leading zeroes; got {pkgrel!r}")
    return Release(pkgver=pkgver, pkgrel=pkgrel)


def validate_pins(upstream_commit: str, bootstrap_sha256: str) -> Pins:
    """Check the two pinned inputs have the shape of a commit id and of a SHA-256 digest."""
    if not COMMIT_PATTERN.fullmatch(upstream_commit):
        raise ReleaseError(
            f"{UPSTREAM_COMMIT_FILE} must hold a full 40-digit lowercase commit id; got {upstream_commit!r}"
        )
    if not SHA256_PATTERN.fullmatch(bootstrap_sha256):
        raise ReleaseError(
            f"{BOOTSTRAP_SHA256_FILE} must hold a 64-digit lowercase SHA-256 digest; got {bootstrap_sha256!r}"
        )
    return Pins(upstream_commit=upstream_commit, bootstrap_sha256=bootstrap_sha256)


def read_file(root: Path, name: str) -> str:
    try:
        text = (root / name).read_text(encoding="utf-8")
    except OSError as error:
        raise ReleaseError(f"cannot read {name}: {error}") from error
    stripped = text.strip()
    if text != stripped + "\n" or "\n" in stripped:
        raise ReleaseError(f"{name} must hold one line and end with a newline")
    return stripped


def read_release(root: Path) -> Release:
    """Read `pkgver` and `pkgrel` from a checkout."""
    return validate(read_file(root, PKGVER_FILE), read_file(root, PKGREL_FILE))


def read_pins(root: Path) -> Pins:
    """Read `upstream-commit` and `bootstrap-sha256` from a checkout."""
    return validate_pins(read_file(root, UPSTREAM_COMMIT_FILE), read_file(root, BOOTSTRAP_SHA256_FILE))


def parse_tag(tag: str) -> Release:
    """Split a tag into the pair that produced it."""
    pkgver, separator, pkgrel = tag.rpartition("-")
    if not separator:
        raise ReleaseError(f"a release tag is <pkgver>-<pkgrel>; got {tag!r}")
    return validate(pkgver, pkgrel)


def strip_ref_prefix(ref: str) -> str:
    """Reduce `refs/tags/0.20261208.0-1` to `0.20261208.0-1`, and leave a bare tag alone."""
    prefix = "refs/tags/"
    return ref[len(prefix) :] if ref.startswith(prefix) else ref
