#!/usr/bin/env python3
"""Install a prebuilt x86-64 Blaze from a release of this repository.

Blaze is installed where upstream's own installer puts it, and in the same
shape, so `blaze` finds everything it reads where it looks: the programs go
into `bin` of the Blaze home directory, `blaze` itself under its version with
`blaze` linked to that, and the toolchain shelf into `toolchain`. The release
describes itself in `release.json`: this script reads which archive to
download, its checksum, and which of its files go where, and hardcodes none of
it.

    install.py --list
    install.py
    install.py --release latest
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import stat
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

DEFAULT_REPOSITORY = "KSXGitHub/indexable-blaze-prebuilt-x86-64"
RELEASE_METADATA = "release.json"
HOME_VARIABLE = "BLAZE_HOME"
HOME_DEFAULT = ".blaze"
"""Where `blaze` and upstream's installer both look when `BLAZE_HOME` is unset, under the user's home."""

STALE_DEFAULT = "default"
"""A file in the Blaze home that an earlier `blaze update` may have left, naming
another release to run. Upstream's installer removes it so that the release it
installs is the one that runs, and so does this one."""

LATEST = "latest"

MACHINE_ALIASES = {"amd64": "x86_64", "arm64": "aarch64"}
"""What `platform.machine()` reports on some systems, against the name a target triple uses."""

PINNED_RELEASE: str | None = None
"""The release to install when `--release` is not given, or `None` for the newest.

An `install.py` downloaded from a release carries that release's tag here, so
it installs the release it came from rather than whatever is newest. Passing
`--release latest` asks for the newest either way.
"""


def say(message: str = "") -> None:
    """Tell the person something.

    Narration goes to stderr so that a caller redirecting stdout catches only
    what it asked for. `--list` is the exception: its listing is the answer to
    the question, so it goes to stdout.
    """
    sys.stderr.write(f"{message}\n")
    sys.stderr.flush()


class InstallError(Exception):
    """Something the caller has to fix: a release for another machine, a bad checksum, a home others can write to."""


@dataclass(frozen=True)
class ArchiveDescription:
    file: str
    root: str
    """The one directory the archive holds."""
    programs: tuple[str, ...]
    """The executables in `root`, which go into `bin`."""
    links: tuple[tuple[str, str], ...]
    """`(name, target)` pairs: a link in `bin` named `name`, pointing at the program `target`."""
    shelf: str
    """The directory in `root` whose files go into `toolchain`."""
    sha256: str
    size: int


@dataclass(frozen=True)
class ReleaseDescription:
    tag: str
    pkgver: str
    target: str
    blaze_commit: str
    glibc: str | None
    libraries: tuple[str, ...]
    archive: ArchiveDescription


FieldType = TypeVar("FieldType")


def _field(source: dict[str, Any], key: str, kind: type[FieldType]) -> FieldType:
    if key not in source:
        raise InstallError(f"{RELEASE_METADATA} has no {key!r}")
    value = source[key]
    if not isinstance(value, kind):
        raise InstallError(f"{RELEASE_METADATA} field {key!r} should be {kind.__name__}")
    return value


def _optional_string(source: dict[str, Any], key: str) -> str | None:
    if key not in source:
        raise InstallError(f"{RELEASE_METADATA} has no {key!r}")
    value = source[key]
    if value is not None and not isinstance(value, str):
        raise InstallError(f"{RELEASE_METADATA} field {key!r} should be str or null")
    return value


def _strings(source: dict[str, Any], key: str) -> tuple[str, ...]:
    listed = _field(source, key, list)
    if not all(isinstance(entry, str) for entry in listed):
        raise InstallError(f"{RELEASE_METADATA} field {key!r} should be a list of strings")
    return tuple(listed)


def _plain_name(name: str, key: str) -> str:
    """A file name of one component, which cannot reach outside the directory it is joined to."""
    if not name or name in {".", ".."} or "/" in name or "\0" in name:
        raise InstallError(f"{RELEASE_METADATA} field {key!r} holds {name!r}, which is not a plain file name")
    return name


def parse_release(text: str) -> ReleaseDescription:
    document = json.loads(text)
    if not isinstance(document, dict):
        raise InstallError(f"{RELEASE_METADATA} is not an object")
    raw = _field(document, "archive", dict)
    raw_links = _field(raw, "links", dict)
    if not all(isinstance(target, str) for target in raw_links.values()):
        raise InstallError(f"{RELEASE_METADATA} field 'links' should map names to names")
    programs = tuple(_plain_name(name, "programs") for name in _strings(raw, "programs"))
    links = tuple(
        (_plain_name(name, "links"), _plain_name(target, "links")) for name, target in sorted(raw_links.items())
    )
    for name, target in links:
        if target not in programs:
            raise InstallError(f"{RELEASE_METADATA} links {name} to {target}, which is not one of its programs")
    archive = ArchiveDescription(
        file=_plain_name(_field(raw, "file", str), "file"),
        root=_plain_name(_field(raw, "root", str), "root"),
        programs=programs,
        links=links,
        shelf=_plain_name(_field(raw, "shelf", str), "shelf"),
        sha256=_field(raw, "sha256", str),
        size=_field(raw, "size", int),
    )
    return ReleaseDescription(
        tag=_field(document, "tag", str),
        pkgver=_field(document, "pkgver", str),
        target=_field(document, "target", str),
        blaze_commit=_field(document, "blaze_commit", str),
        glibc=_optional_string(document, "glibc"),
        libraries=_strings(document, "libraries"),
        archive=archive,
    )


def blaze_home(override: Path | None) -> Path:
    """Where Blaze is installed: `--home`, else `BLAZE_HOME`, else `~/.blaze`, as `blaze` itself reads it."""
    if override is not None:
        return override
    configured = os.environ.get(HOME_VARIABLE)
    if configured:
        return Path(configured)
    return Path.home() / HOME_DEFAULT


def check_platform(target: str) -> None:
    """Refuse a release whose binaries this machine cannot run."""
    architecture, _, rest = target.partition("-")
    machine = platform.machine().lower()
    machine = MACHINE_ALIASES.get(machine, machine)
    system = "linux" if "-linux-" in f"-{rest}-" else None
    if machine != architecture or sys.platform != system:
        raise InstallError(
            f"this release is built for {target}, which does not run on {sys.platform} {platform.machine()}"
        )


def prepare_home(home: Path) -> None:
    """Make the Blaze home if it is not there, and refuse one that other users can write to.

    `blaze` refuses to run with such a home, because what it stores there is
    what it later runs. A home made here is private to the user, whatever the
    umask would have made it.
    """
    if not home.exists():
        home.mkdir(parents=True)
        home.chmod(0o700)
        return
    if not home.is_dir():
        raise InstallError(f"{home} is not a directory")
    if home.stat().st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise InstallError(
            f"other users can write to {home}, which `blaze` refuses to run with; "
            f"make it private with `chmod 0700 {home}` and run this again"
        )


def fetch(url: str) -> bytes:
    try:
        with urllib.request.urlopen(url) as response:
            body: bytes = response.read()
            return body
    except urllib.error.HTTPError as error:
        raise InstallError(f"{url} answered {error.code} {error.reason}") from error
    except urllib.error.URLError as error:
        raise InstallError(f"{url} could not be reached: {error.reason}") from error


def latest_tag(repository: str) -> str:
    document = json.loads(fetch(f"https://api.github.com/repos/{repository}/releases/latest"))
    if not isinstance(document, dict):
        raise InstallError("the GitHub release API returned something unexpected")
    return _field(document, "tag_name", str)


class Source:
    """Where the release's files are read from."""

    def __init__(self, repository: str, tag: str | None, directory: Path | None) -> None:
        self.directory = directory
        self.repository = repository
        if directory is not None:
            self.tag = tag or ""
        else:
            self.tag = tag or latest_tag(repository)

    def read_bytes(self, name: str) -> bytes:
        """The content of the named release file."""
        if self.directory is None:
            return fetch(f"https://github.com/{self.repository}/releases/download/{self.tag}/{name}")
        local = self.directory / name
        if not local.is_file():
            raise InstallError(f"{local} does not exist")
        return local.read_bytes()

    def copy_to(self, name: str, destination: Path) -> Path:
        """Put the named release file at `destination` and return it."""
        destination.write_bytes(self.read_bytes(name))
        return destination


def human_size(size: int) -> str:
    """A size a reader can compare at a glance, in the unit that suits it."""
    return f"{size / 1e6:.1f} MB" if size >= 1_000_000 else f"{size / 1e3:.0f} kB"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def unpack(archive: ArchiveDescription, source: Source, scratch: Path) -> Path:
    """Check the archive against its recorded checksum, unpack it, and return its one directory.

    `filter="data"` refuses a member that would land outside `scratch`, a link
    that points outside it, and a device or other special file, which no archive
    of this repository holds.
    """
    archive_path = source.copy_to(archive.file, scratch / archive.file)
    actual = sha256_of(archive_path)
    if actual != archive.sha256:
        raise InstallError(f"{archive.file} hashes to {actual}, not the {archive.sha256} the release records")
    unpacked = scratch / "unpacked"
    with tarfile.open(archive_path, "r:xz") as opened:
        opened.extractall(unpacked, filter="data")
    root = unpacked / archive.root
    for program in archive.programs:
        if not (root / program).is_file() or (root / program).is_symlink():
            raise InstallError(f"{archive.file} has no program {program} in {archive.root}")
    if not (root / archive.shelf).is_dir():
        raise InstallError(f"{archive.file} has no toolchain shelf {archive.shelf} in {archive.root}")
    return root


def put(source: Path, directory: Path, name: str, mode: int) -> None:
    """Copy a file into `directory` beside its final name and rename it there.

    A program that is running goes on running the file it started from, and
    the next command runs the new one, which is how upstream's installer
    replaces a program a daemon is running.
    """
    staged = directory / f".{name}.blaze-new"
    shutil.copyfile(source, staged)
    staged.chmod(mode)
    os.replace(staged, directory / name)


def link(directory: Path, name: str, target: str) -> None:
    """Point `<directory>/<name>` at `target`, written beside its final name and renamed over it."""
    staged = directory / f".{name}.blaze-new"
    staged.unlink(missing_ok=True)
    staged.symlink_to(target)
    os.replace(staged, directory / name)


def subdirectory(home: Path, name: str) -> Path:
    """A directory of the Blaze home, made writable by the user alone if it is made here."""
    directory = home / name
    if not directory.is_dir():
        directory.mkdir()
        directory.chmod(0o755)
    return directory


def install(description: ReleaseDescription, root: Path, home: Path) -> None:
    """Put the unpacked archive's programs, links and shelf into the Blaze home."""
    archive = description.archive
    programs = subdirectory(home, "bin")
    for program in archive.programs:
        put(root / program, programs, program, 0o755)
        say(f"  installed {programs / program}")
    for name, target in archive.links:
        link(programs, name, target)
        say(f"  linked {programs / name} -> {target}")
        # Upstream's installer keeps one versioned program per link, and
        # removes the others an earlier release left.
        for stale in programs.glob(f"{name}-[0-9]*"):
            if stale.name != target and stale.is_file() and not stale.is_symlink():
                stale.unlink()
                say(f"  removed {stale}, which an earlier release installed")

    shelf = subdirectory(home, "toolchain")
    added = kept = 0
    for entry in sorted((root / archive.shelf).iterdir()):
        if not entry.is_file():
            continue
        # Every file in the shelf is named after its content, so one that is
        # there already is this one.
        if (shelf / entry.name).is_file():
            kept += 1
            continue
        put(entry, shelf, entry.name, 0o644)
        added += 1
    say(f"  toolchain shelf in {shelf}: {added} new, {kept} already there")

    stale_default = home / STALE_DEFAULT
    if stale_default.is_file() or stale_default.is_symlink():
        stale_default.unlink()
        say(f"  removed {stale_default}, so the release installed here is the one that runs")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="print what the release holds and stop")
    parser.add_argument(
        "--release",
        default=PINNED_RELEASE,
        metavar="TAG",
        help=f"which release to install, or {LATEST} for the newest (default: {PINNED_RELEASE or LATEST})",
    )
    parser.add_argument("--repository", default=DEFAULT_REPOSITORY, help="owner/name to download from")
    parser.add_argument(
        "--from-dir",
        type=Path,
        default=None,
        metavar="DIR",
        help="read the release from a directory instead of downloading it",
    )
    parser.add_argument(
        "--home",
        type=Path,
        default=None,
        metavar="DIR",
        help=f"the Blaze home directory (default: ${HOME_VARIABLE}, else ~/{HOME_DEFAULT})",
    )
    parser.add_argument("--dry-run", action="store_true", help="say what would be installed and stop")
    arguments = parser.parse_args(argv)

    wanted_tag = None if arguments.release == LATEST else arguments.release
    source = Source(arguments.repository, wanted_tag, arguments.from_dir)
    description = parse_release(source.read_bytes(RELEASE_METADATA).decode("utf-8"))
    archive = description.archive

    if arguments.list:
        sys.stdout.write(f"{description.tag} for {description.target}, built from Blaze {description.blaze_commit}\n")
        loads = ", ".join(description.libraries)
        if description.glibc is None:
            sys.stdout.write(f"  loads {loads}, and names no glibc version\n")
        else:
            sys.stdout.write(f"  needs glibc {description.glibc} or newer and {loads}\n")
        sys.stdout.write(f"  {archive.file}  {human_size(archive.size)}\n")
        for program in archive.programs:
            sys.stdout.write(f"    {program}\n")
        return 0

    check_platform(description.target)
    home = blaze_home(arguments.home).absolute()
    say(f"installing Blaze {description.pkgver} ({description.tag}) for {description.target} into {home}")
    if arguments.dry_run:
        say(f"  {archive.file}: {human_size(archive.size)}")
        return 0

    prepare_home(home)
    say(f"  {archive.file}: {human_size(archive.size)}")
    with tempfile.TemporaryDirectory() as scratch:
        root = unpack(archive, source, Path(scratch))
        install(description, root, home)

    say()
    say(f"put {home / 'bin'} on PATH, then `blaze --version`")
    say("blaze downloads the Rust toolchain it builds with at the first build, or now with `blaze toolchain`")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except InstallError as error:
        say(f"install: {error}")
        sys.exit(1)
