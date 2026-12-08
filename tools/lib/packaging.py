"""Write the staging tree into the release archive, then checksum and describe it.

The archive is written byte-for-byte deterministically: entries are sorted,
ownership is dropped, permissions are reduced to executable or not, every mtime
is the upstream commit date, and xz is given a fixed preset and integrity check.
So the archive does not record when or in which directory it was written, and
what the compiler produced is all that is left to differ.
"""

from __future__ import annotations

import json
import lzma
import os
import shutil
import tarfile
from dataclasses import dataclass
from pathlib import Path

from . import elf_needs, layout, manifest, release
from .checksums import sha256_of
from .gitcmd import git_output

XZ_PRESET = 6
"""The preset upstream's release build gives `xz`, which keeps decompression
within the memory any machine that runs Blaze has."""


@dataclass(frozen=True)
class Entry:
    """One member of the archive: a directory, a file copied from the staging tree, or a link."""

    name: str
    source: Path | None = None
    link: str | None = None
    executable: bool = False


def archive_entries(stage: Path, pkgver: str, root: str) -> list[Entry]:
    """Every member of the archive, sorted by name.

    The compiler is stored under its versioned name, and `blaze` is a link to
    it. Every program the manifest lists is executable, and nothing else is.
    """
    compiler = manifest.versioned_compiler(pkgver)
    programs = {program.binary for program in manifest.PROGRAMS}
    entries = [Entry(root), Entry(f"{root}/{manifest.COMPILER.binary}", link=compiler)]
    for path in stage.rglob("*"):
        relative = path.relative_to(stage).as_posix()
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise SystemExit(f"package: {path} is neither a file nor a directory")
        if path.is_dir():
            entries.append(Entry(f"{root}/{relative}"))
            continue
        name = compiler if relative == manifest.COMPILER.binary else relative
        entries.append(Entry(f"{root}/{name}", source=path, executable=relative in programs))
    missing = sorted(programs - {entry.source.name for entry in entries if entry.source is not None})
    if missing:
        raise SystemExit(f"package: the staging tree has no {', '.join(missing)}")
    entries.sort(key=lambda entry: entry.name)
    return entries


def write_archive(entries: list[Entry], destination: Path, epoch: int) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with lzma.open(destination, "wb", format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, preset=XZ_PRESET) as compressed:
        with tarfile.open(fileobj=compressed, mode="w", format=tarfile.GNU_FORMAT) as archive:
            for entry in entries:
                info = tarfile.TarInfo(entry.name)
                info.mtime = epoch
                if entry.link is not None:
                    info.type = tarfile.SYMTYPE
                    info.linkname = entry.link
                    info.mode = 0o777
                    archive.addfile(info)
                elif entry.source is None:
                    info.type = tarfile.DIRTYPE
                    info.mode = 0o755
                    archive.addfile(info)
                else:
                    info.size = entry.source.stat().st_size
                    info.mode = 0o755 if entry.executable else 0o644
                    with entry.source.open("rb") as content:
                        archive.addfile(info, content)
    os.utime(destination, (epoch, epoch))


INSTALLER_PIN = "PINNED_RELEASE: str | None = None"
"""The assignment in `install.py` that `stamp_installer` replaces."""


def stamp_installer(source: Path, destination: Path, tag: str) -> None:
    """Write `install.py` out with `tag` as the release it installs by default.

    The checkout's copy installs the newest release, which is the wrong default
    for a copy uploaded to one: a consumer who downloads
    `releases/download/<tag>/install.py` asked for `<tag>`, and the copy served
    as `releases/latest/download/install.py` is the newest release's own. The
    pin is a default rather than a lock, so `--release latest` still reaches the
    newest from either copy.

    Replacing an assignment leaves the uploaded file a plain script with nothing
    to work out at run time. Renaming the constant in `install.py` would
    otherwise upload an installer that still tracks the newest release, so the
    assignment has to be there exactly once and what comes out has to compile.
    """
    text = source.read_text(encoding="utf-8")
    found = text.count(INSTALLER_PIN)
    if found != 1:
        raise SystemExit(f"package: {source} holds {found} copies of {INSTALLER_PIN!r}, not one")
    stamped = text.replace(INSTALLER_PIN, f'PINNED_RELEASE: str | None = "{tag}"')
    compile(stamped, str(destination), "exec")
    destination.write_text(stamped, encoding="utf-8")


def what_programs_need(stage: Path) -> tuple[str | None, list[str]]:
    """The newest glibc any program names, or None when none names one, and
    every library any of them loads, in the order they name them."""
    glibc: str | None = None
    libraries: list[str] = []
    for program in manifest.PROGRAMS:
        needs = elf_needs.needs_of(stage / program.binary)
        if needs.glibc is not None and (
            glibc is None or elf_needs.version_numbers(needs.glibc) > elf_needs.version_numbers(glibc)
        ):
            glibc = needs.glibc
        libraries += [library for library in needs.libraries if library not in libraries]
    return glibc, libraries


def write_archives(plan: layout.Layout, *, dist: Path | None = None) -> Path:
    """Write the archive and its description, and return the directory holding them.

    The directory defaults to what the layout says, so the usual call passes
    only the layout.
    """
    dist = plan.dist if dist is None else dist
    identity: release.Release = plan.release
    commit = git_output(["rev-parse", "HEAD"], cwd=plan.source).strip()
    if commit != plan.pins.upstream_commit:
        raise SystemExit(f"package: {plan.source} is at {commit}, but upstream-commit pins {plan.pins.upstream_commit}")
    epoch = plan.source_date_epoch()
    stage = plan.blaze_stage

    shutil.rmtree(dist, ignore_errors=True)
    dist.mkdir(parents=True)

    root = manifest.archive_root(identity.tag)
    entries = archive_entries(stage, identity.pkgver, root)
    archive = dist / manifest.archive_name(identity.tag)
    write_archive(entries, archive, epoch)
    compiler = manifest.versioned_compiler(identity.pkgver)
    programs = sorted(entry.name.removeprefix(f"{root}/") for entry in entries if entry.executable)
    described: dict[str, object] = {
        "file": archive.name,
        "root": root,
        "programs": programs,
        "links": {manifest.COMPILER.binary: compiler},
        "shelf": manifest.SHELF_DIRECTORY,
        "size": archive.stat().st_size,
        "sha256": sha256_of(archive),
    }

    # The installer is uploaded beside the archive, so that a consumer who has
    # the release has everything needed to read it. Writing it out rather than
    # preserving the checkout's own timestamp keeps dist/ a function of the
    # release alone.
    installer = dist / manifest.INSTALLER
    stamp_installer(plan.repo / manifest.INSTALLER, installer, identity.tag)
    installer.chmod(0o755)
    os.utime(installer, (epoch, epoch))

    uploaded = ((described["sha256"], archive.name), (sha256_of(installer), manifest.INSTALLER))
    (dist / manifest.CHECKSUMS).write_text(
        "".join(f"{digest}  {name}\n" for digest, name in uploaded), encoding="utf-8"
    )

    glibc, libraries = what_programs_need(stage)
    metadata: dict[str, object] = {
        "pkgver": identity.pkgver,
        "pkgrel": identity.pkgrel,
        "tag": identity.tag,
        "target": manifest.TARGET,
        "blaze_commit": commit,
        "bootstrap": {"file": manifest.bootstrap_name(identity.pkgver), "sha256": plan.pins.bootstrap_sha256},
        "source_date_epoch": epoch,
        "glibc": glibc,
        "libraries": libraries,
        "installer": manifest.INSTALLER,
        "archive": described,
    }
    (dist / manifest.RELEASE_METADATA).write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return dist
