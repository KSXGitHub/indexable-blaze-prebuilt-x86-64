#!/usr/bin/env python3
"""Pin another upstream release: write `pkgver`, and the commit and bootstrap checksum it names upstream.

Both pins are facts about what upstream published under the version, so they
are read off upstream rather than typed: the commit from the tag `v<version>`,
and the checksum from the `SHA256SUMS` published with the release. `pkgrel`
restarts at `0` when the version changes and is left alone when it does not.
"""

from __future__ import annotations

import argparse
import os
import sys

from lib import layout, manifest, release, upstream
from lib.checksums import ChecksumsError, parse_checksums
from lib.console import say
from lib.gitcmd import GitError
from lib.run import CommandError

CHECKSUMS = "SHA256SUMS"
"""What upstream publishes beside each release's archives."""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="an upstream release, such as 0.20261208.0, which upstream tags v<version>")
    arguments = parser.parse_args(argv)

    root = layout.repository_root()
    pkgver = arguments.version.removeprefix("v")
    try:
        unchanged = release.read_file(root, release.PKGVER_FILE) == pkgver
        pkgrel = release.read_file(root, release.PKGREL_FILE) if unchanged else "0"
    except release.ReleaseError:
        pkgrel = "0"
    identity = release.validate(pkgver, pkgrel)

    repository = os.environ.get("BLAZE_REPO") or layout.BLAZE_REPO_DEFAULT
    releases = os.environ.get("BLAZE_RELEASES") or layout.BLAZE_RELEASES_DEFAULT
    commit = upstream.resolve_tag(repository, identity.upstream_tag)
    sums_url = f"{releases}/{identity.upstream_tag}/{CHECKSUMS}"
    published = parse_checksums(upstream.read_text(sums_url))
    archive = manifest.bootstrap_name(identity.pkgver)
    if archive not in published:
        raise CommandError(f"{sums_url} lists no {archive}, so upstream published no ARM64 Linux archive to build with")
    pins = release.validate_pins(commit, published[archive])

    for name, content in (
        (release.PKGVER_FILE, identity.pkgver),
        (release.PKGREL_FILE, identity.pkgrel),
        (release.UPSTREAM_COMMIT_FILE, pins.upstream_commit),
        (release.BOOTSTRAP_SHA256_FILE, pins.bootstrap_sha256),
    ):
        (root / name).write_text(f"{content}\n", encoding="utf-8")
    say(f"bump: pinned {identity.upstream_tag} at {commit} and {archive}, so the release is {identity.tag}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ChecksumsError, CommandError, GitError, upstream.UpstreamError, release.ReleaseError) as error:
        say(f"bump: {error}")
        sys.exit(1)
