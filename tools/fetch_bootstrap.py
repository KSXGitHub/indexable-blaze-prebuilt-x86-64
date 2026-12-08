#!/usr/bin/env python3
"""Download upstream's ARM64 archive of this version, check it, unpack it, and install its `blaze` for the build.

The archive is kept once it has checked out, so a rebuild does not download it
again, and is checked again every time it is read.
"""

from __future__ import annotations

import sys

from lib import bootstrap, layout, manifest
from lib.console import say
from lib.host import HostError, require_host
from lib.release import ReleaseError
from lib.run import CommandError
from lib.upstream import UpstreamError


def main() -> int:
    plan = layout.read()
    require_host(manifest.BOOTSTRAP_TARGET)
    if not (plan.source / ".git").is_dir():
        raise CommandError(f"no checkout at {plan.source}; fetch the source first, whose installer this runs")
    archive = bootstrap.fetch(plan)
    bootstrap.unpack(archive, plan.bootstrap)
    bootstrap.install(plan, archive)
    say(f"fetch-bootstrap: {archive.name} is installed in {plan.blaze_home}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (CommandError, HostError, ReleaseError, UpstreamError) as error:
        say(f"fetch-bootstrap: {error}")
        sys.exit(1)
