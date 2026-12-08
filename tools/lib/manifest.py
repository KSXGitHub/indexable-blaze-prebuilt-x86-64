"""What the release archive holds, where each part comes from, and what the release uploads.

The archive is laid out the way upstream lays out each of its own per-target
archives: one directory holding the programs, the toolchain shelf, and
upstream's licences and README. Upstream's `install.sh` reads that layout when
`BLAZE_ARCHIVE` names an archive, so the archive installs through it as well as
through `install.py`.
"""

from __future__ import annotations

from dataclasses import dataclass

TARGET = "x86_64-unknown-linux-gnu"
"""What this repository builds Blaze for."""

BOOTSTRAP_TARGET = "aarch64-unknown-linux-gnu"
"""What upstream's bootstrap archive is built for, which is also where the build runs."""


@dataclass(frozen=True)
class Program:
    """One executable `blaze build -p <package> --bin <binary>` produces."""

    package: str
    binary: str
    """The binary target's name, which is also the program's name in the staging tree."""


COMPILER = Program("blaze-cli", "blaze")

PROGRAMS: tuple[Program, ...] = (
    Program("blaze-fact-shim", "blaze-fact-shim"),
    COMPILER,
    Program("blaze-launcher", "blaze-launcher"),
)
"""Every program the archive holds, in the order the build compiles them.

`blaze-fact-shim` comes first because it is the smallest, so a cross-build that
cannot work at all fails in minutes rather than after the compiler has been
compiled. Upstream's release build puts it first for the same reason.
"""

SHELF_DIRECTORY = "toolchain"
"""Upstream's toolchain shelf: the content-addressed manifest that pins the
toolchain, and the `std` source packs it names. Upstream's release build puts
one shelf into the archive of every target, so the build copies it out of the
bootstrap archive. `blaze` reads it from `toolchain` inside its home directory,
where both installers put it."""

DOCUMENTS = ("LICENSE-APACHE", "LICENSE-MIT", "README.md")
"""Copied from upstream's source checkout into the archive, as upstream's release build copies them."""

HOME_DIRECTORY = ".blaze"
"""Blaze's home, beneath the user's home. `blaze` reads its toolchain shelf
from `.blaze/toolchain` beneath `HOME` whatever `BLAZE_HOME` says, so a
`BLAZE_HOME` anywhere else leaves it without the shelf installed there."""

STAGED = "blaze"
"""The directory of the build directory that the build assembles the archive's content in."""


def versioned_compiler(pkgver: str) -> str:
    """The name the compiler is stored under in the archive and in an installation.

    The archive holds `blaze` as a link to this name, as upstream's archives do,
    and both installers install the program under it, so `ps` and `top` show
    which version a running `blaze` is.
    """
    return f"blaze-{pkgver}"


def archive_root(tag: str) -> str:
    """The one directory the archive holds."""
    return f"blaze-{tag}-{TARGET}"


def archive_name(tag: str) -> str:
    return f"{archive_root(tag)}.tar.xz"


def bootstrap_name(pkgver: str) -> str:
    """The file name of upstream's ARM64 Linux archive of `pkgver`."""
    return f"blaze-v{pkgver}-{BOOTSTRAP_TARGET}.tar.xz"


RELEASE_METADATA = "release.json"
"""Names the archive, its checksum and what it holds. Read by `install.py`,
which therefore hardcodes none of this."""

CHECKSUMS = "SHA256SUMS"
"""Every uploaded file's checksum, in the format `sha256sum --check` reads."""

INSTALLER = "install.py"
"""Uploaded beside the archive so that a release is enough on its own."""
