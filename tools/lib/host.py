"""Which target triple the running machine is, for the steps that only work on one."""

from __future__ import annotations

import platform
import sys

MACHINE_ALIASES = {"amd64": "x86_64", "arm64": "aarch64"}
"""What `platform.machine()` reports on some systems, against the name a target triple uses."""


class HostError(Exception):
    """A step run on a machine it cannot work on."""


def host_target(machine: str, system: str) -> str | None:
    """The `*-unknown-linux-gnu` triple of a Linux machine, or nothing for any other system."""
    if system != "linux":
        return None
    normalized = machine.lower()
    return f"{MACHINE_ALIASES.get(normalized, normalized)}-unknown-linux-gnu"


def require_host(target: str) -> None:
    """Stop unless this machine is `target`."""
    found = host_target(platform.machine(), sys.platform)
    if found != target:
        raise HostError(f"this step runs on {target}, and this machine is {found or sys.platform}")
