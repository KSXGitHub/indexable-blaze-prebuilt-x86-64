#!/usr/bin/env python3
"""Write the staging tree into an archive a second time and check it comes out identical.

This catches the ordinary ways an archive stops being reproducible: a directory
walked in filesystem order, an mtime read off the disk, a compressor that
records when it ran.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from lib import layout, manifest, packaging
from lib.console import say


def main() -> int:
    plan = layout.read()
    first = (plan.dist / manifest.CHECKSUMS).read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory() as scratch:
        second = packaging.write_archives(plan, dist=Path(scratch) / "dist")
        again = (second / manifest.CHECKSUMS).read_text(encoding="utf-8")

    if first != again:
        say("✖ a second archive of the same staging tree hashed differently")
        for line in sorted(set(again.splitlines()) - set(first.splitlines())):
            say(f"    {line}")
        return 1
    say("check-packaging: a second archive of the same staging tree hashes the same")
    return 0


if __name__ == "__main__":
    sys.exit(main())
