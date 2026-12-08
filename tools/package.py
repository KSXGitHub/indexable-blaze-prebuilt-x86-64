#!/usr/bin/env python3
"""Write the staging tree into the release archive under dist/."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lib import elf_needs, layout, manifest, packaging
from lib.console import say
from lib.gitcmd import GitError
from lib.release import ReleaseError
from lib.run import CommandError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    # Every path defaults to what `tools/lib/layout.py` says, so the usual call
    # takes no arguments at all.
    parser.add_argument("--dist", type=Path, default=None, help="where the archive is written")
    arguments = parser.parse_args(argv)

    dist = packaging.write_archives(layout.read(), dist=arguments.dist)
    # Nothing reads this, so it is narration: what was written, for whoever ran
    # the command. The files themselves are what the next step consumes.
    say((dist / manifest.CHECKSUMS).read_text(encoding="utf-8").rstrip())
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (CommandError, GitError, ReleaseError, elf_needs.ElfError) as error:
        say(f"package: {error}")
        sys.exit(1)
