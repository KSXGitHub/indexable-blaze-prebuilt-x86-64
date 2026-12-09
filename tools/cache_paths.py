#!/usr/bin/env python3
"""Print the directories the build cache carries from one run to the next, one per line.

The build action reads the list into the paths `actions/cache` saves and
restores, so the build root is named once, in `tools/lib/layout.py`.
"""

from __future__ import annotations

import sys

from lib import layout
from lib.console import say
from lib.release import ReleaseError


def main() -> int:
    plan = layout.read()
    sys.stdout.write("".join(f"{directory}\n" for directory in plan.cached))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ReleaseError as error:
        say(f"cache-paths: {error}")
        sys.exit(1)
