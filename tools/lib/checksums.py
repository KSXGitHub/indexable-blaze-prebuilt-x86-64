"""Hashing a file, and reading what `sha256sum` writes."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .take import take_literal, take_while

BLOCK = 1 << 20
HEX = frozenset("0123456789abcdef")
DIGEST_LENGTH = 64


class ChecksumsError(Exception):
    """A checksum file that is not in the format `sha256sum` writes."""


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(BLOCK), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_checksums(text: str) -> dict[str, str]:
    """Read `sha256sum` output: a hex digest, a two-character separator, a name."""
    entries: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        digest = take_while(line, HEX)
        if digest is None or len(digest[0]) != DIGEST_LENGTH:
            raise ChecksumsError(f"line {number} does not begin with a {DIGEST_LENGTH}-character digest: {line!r}")
        value, rest = digest
        # `sha256sum` separates with two spaces, or a space and an asterisk for
        # a file it read in binary mode.
        separator = take_literal(rest, "  ") or take_literal(rest, " *")
        if separator is None:
            raise ChecksumsError(f"line {number} has no separator after the digest: {line!r}")
        _, name = separator
        if not name:
            raise ChecksumsError(f"line {number} names no file: {line!r}")
        entries[name] = value
    if not entries:
        raise ChecksumsError("the checksum file is empty")
    return entries
