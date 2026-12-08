#!/usr/bin/env python3
"""Put the Blaze source for this release where the build reads it.

The checkout is the pinned upstream commit and nothing before it, and is left
alone when it is already at that commit so that a rebuild does not refetch it.
This is also where `upstream-commit` is checked against upstream's tag
`v<pkgver>`, which nothing can do without asking upstream.
"""

from __future__ import annotations

import shutil
import sys

from lib import layout, upstream
from lib.console import say
from lib.gitcmd import GitError
from lib.release import ReleaseError
from lib.run import CommandError


def main() -> int:
    plan = layout.read()
    commit = plan.pins.upstream_commit
    tag = plan.release.upstream_tag
    source = plan.source

    tagged = upstream.resolve_tag(plan.blaze_repo, tag)
    if tagged != commit:
        raise CommandError(
            f"upstream's {tag} names {tagged}, but upstream-commit pins {commit}; "
            f"`just bump {plan.release.pkgver}` pins what the tag names now"
        )

    at_commit = ""
    if (source / ".git").exists():
        try:
            at_commit = upstream.head_commit(source)
        except GitError:
            at_commit = ""

    if at_commit == commit:
        say(f"fetch-source: {source} is already at {commit}")
    else:
        shutil.rmtree(source, ignore_errors=True)
        upstream.fetch_commit(plan.blaze_repo, commit, source)
    say(f"fetch-source: Blaze {plan.release.pkgver} is commit {commit}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (CommandError, GitError, ReleaseError, upstream.UpstreamError) as error:
        say(f"fetch-source: {error}")
        sys.exit(1)
