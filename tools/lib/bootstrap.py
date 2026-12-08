"""Upstream's ARM64 archive: checking it against its pin, unpacking it, and installing the `blaze` it holds.

That `blaze` is what compiles the x86-64 one, as the freshly built ARM64 `blaze`
compiles every other target in upstream's own release build. The archive is
also where the toolchain shelf this release ships comes from.
"""

from __future__ import annotations

import shutil
import tarfile
from pathlib import Path

from . import manifest
from .checksums import sha256_of
from .layout import Layout
from .run import CommandError, run
from .upstream import download

HOME_MODE = 0o700
"""`blaze` refuses a home directory other users can write to, and a umask of
`002` makes one, so the mode is set rather than left to the umask. It is set on
`HOME` as well as on `BLAZE_HOME` beneath it."""


def fetch(plan: Layout) -> Path:
    """Download the archive unless it is already there, then check it against `bootstrap-sha256`."""
    archive = plan.bootstrap_archive
    if not archive.is_file():
        download(plan.bootstrap_url, archive)
    actual = sha256_of(archive)
    if actual != plan.pins.bootstrap_sha256:
        archive.unlink()
        raise CommandError(
            f"{plan.bootstrap_url} hashes to {actual}, but bootstrap-sha256 pins {plan.pins.bootstrap_sha256}"
        )
    return archive


def only_directory(directory: Path) -> Path:
    """The one entry of `directory`, which has to be a directory, as every upstream archive holds."""
    entries = list(directory.iterdir())
    if len(entries) != 1 or not entries[0].is_dir() or entries[0].is_symlink():
        names = ", ".join(sorted(entry.name for entry in entries)) or "nothing"
        raise CommandError(f"the archive should hold one directory, and holds {names}")
    return entries[0]


def unpack(archive: Path, destination: Path) -> None:
    """Unpack the one directory the archive holds as `destination`, replacing what was there."""
    scratch = destination.with_name(f".{destination.name}.unpacking")
    shutil.rmtree(scratch, ignore_errors=True)
    scratch.mkdir(parents=True)
    with tarfile.open(archive, "r:xz") as opened:
        opened.extractall(scratch, filter="data")
    unpacked = only_directory(scratch)
    shelf = unpacked / manifest.SHELF_DIRECTORY
    if not shelf.is_dir() or not any(shelf.iterdir()):
        raise CommandError(f"{archive.name} holds no toolchain shelf at {manifest.SHELF_DIRECTORY}/")
    shutil.rmtree(destination, ignore_errors=True)
    unpacked.rename(destination)
    scratch.rmdir()


def install(plan: Layout, archive: Path) -> None:
    """Install the archive into the build's `BLAZE_HOME` with upstream's own installer.

    `BLAZE_ARCHIVE` has the installer take this archive rather than download
    one. The Rust toolchain, the manual pages and the shell completions it would
    otherwise install are left out: `blaze warm-toolchain` fetches what the build
    needs, and the build reads no manual.
    """
    for home in (plan.home, plan.blaze_home):
        home.mkdir(parents=True, exist_ok=True)
        home.chmod(HOME_MODE)
    run(
        ["sh", plan.source / "site" / "install.sh", "--verbose"],
        extra_env={
            "BLAZE_ARCHIVE": str(archive),
            "HOME": str(plan.home),
            "BLAZE_HOME": str(plan.blaze_home),
            "BLAZE_NO_TOOLCHAIN": "1",
            "BLAZE_NO_MAN": "1",
            "BLAZE_NO_COMPLETIONS": "1",
        },
    )


def compiler(plan: Layout) -> Path:
    """The installed bootstrap `blaze`."""
    return plan.blaze_home / "bin" / manifest.COMPILER.binary
