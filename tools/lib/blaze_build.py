"""Driving the bootstrap `blaze` to cross-compile the x86-64 programs, and judging what it produces.

Every invocation here is one upstream's release build makes for its own
x86-64 target, run by upstream's own ARM64 `blaze` of the same version, so the
build differs from upstream's only in the machine it runs on.
"""

from __future__ import annotations

import os
from pathlib import Path

from . import manifest
from .elf_needs import Needs, version_numbers
from .layout import Layout
from .release import SHA256_PATTERN

SYSROOT = Path("/usr/x86_64-linux-gnu")
"""The x86-64 glibc headers and libraries the programs are linked against,
where Debian and Ubuntu install them."""

SYSROOT_MARKER = "include/features.h"
"""A file `SYSROOT` holds once the headers are installed."""

SYSROOT_PACKAGE = "libc6-dev-amd64-cross"
"""The Debian and Ubuntu package that installs `SYSROOT`."""

SYSROOT_VARIABLE = "BLAZE_SYSROOT_X86_64_UNKNOWN_LINUX_GNU"
"""Where `blaze` reads the x86-64 sysroot from, which upstream pins no archive of."""

RELEASE_FILE = "crates/blaze-cli/RELEASE"
"""The version `blaze --version` prints, which an upstream checkout leaves at a
development placeholder and upstream's release build overwrites before it
builds. `BLAZE_RELEASE` in the environment takes precedence over it in a cargo
build, so the build sets both."""

PINNED_FILE = "crates/blaze-toolchain/PINNED"
"""Where the source names the toolchain manifest it pins, as the manifest's
SHA-256 digest, which is also its file name in the shelf. Upstream's release
build refuses an archive whose shelf does not hold that file."""

CLANG_INSTALLER = ".github/actions/blaze/ensure-clang.sh"
"""Upstream's script that downloads the clang its pins name into `BLAZE_HOME`,
which native build scripts run with."""

ELF_CLASS = "ELF64"
MACHINE = "Advanced Micro Devices X86-64"
"""How `readelf` names the x86-64 instruction set."""

GLIBC_CEILING = "2.34"
"""The newest glibc a program may need. Upstream's installer refuses a machine
with an older one, and upstream's release build refuses a program that needs a
newer one."""

ISOC23_PREFIX = "__isoc23_"
"""The prefix of the C23 variants of `strtol` and its kin, which glibc 2.38
added and which a program compiled against newer headers can import."""


def environment(plan: Layout) -> dict[str, str]:
    """What `blaze` runs with, over the caller's environment.

    `BLAZE_NO_LAN_PEER` keeps `blaze` from taking compiled records from another
    machine on the network, so what the build reads is what this machine
    compiled. `BLAZE_NO_UPDATE_CHECK` keeps it from asking upstream whether the
    bootstrap is the newest release, which the build has no use for.
    """
    return {
        "HOME": str(plan.home),
        "BLAZE_HOME": str(plan.blaze_home),
        "PATH": f"{plan.blaze_home / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}",
        SYSROOT_VARIABLE: str(SYSROOT),
        "BLAZE_RELEASE": plan.release.pkgver,
        "BLAZE_NO_LAN_PEER": "1",
        "BLAZE_NO_UPDATE_CHECK": "1",
    }


def build_command(compiler: Path, program: manifest.Program, destination: Path) -> list[str | Path]:
    return [
        compiler,
        "build",
        "--aot-experimental",
        "--target",
        manifest.TARGET,
        "--package",
        program.package,
        "--bin",
        program.binary,
        "--output",
        destination,
        "--stats",
    ]


def problems(needs: Needs) -> list[str]:
    """Why a built program is not one this release can ship, or nothing if it is."""
    found: list[str] = []
    if needs.elf_class != ELF_CLASS:
        found.append(f"it is {needs.elf_class}, not {ELF_CLASS}")
    if needs.machine != MACHINE:
        found.append(f"it is built for {needs.machine}, not {MACHINE}")
    if needs.glibc is not None and version_numbers(needs.glibc) > version_numbers(GLIBC_CEILING):
        found.append(f"it needs glibc {needs.glibc}, newer than {GLIBC_CEILING}")
    imported = [symbol for symbol in needs.undefined if symbol.startswith(ISOC23_PREFIX)]
    if imported:
        found.append(f"it imports {', '.join(imported)}, which glibc {GLIBC_CEILING} does not have")
    return found


def pinned_manifest(text: str) -> str | None:
    """The manifest name `PINNED_FILE` holds, or None when it holds no digest."""
    name = text.strip()
    return name if SHA256_PATTERN.fullmatch(name) else None
