"""What the archive holds and how it is written, which `just check-packaging` can only check after a build."""

from __future__ import annotations

import tarfile
import tempfile
import unittest
from pathlib import Path

from lib import manifest, packaging
from lib.checksums import sha256_of

PKGVER = "0.20261208.0"
ROOT = manifest.archive_root(f"{PKGVER}-0")
EPOCH = 1796688000


def write_stage(stage: Path) -> None:
    """A staging tree of the shape `tools/build_blaze.py` assembles, with stand-in content."""
    (stage / manifest.SHELF_DIRECTORY).mkdir(parents=True)
    for program in manifest.PROGRAMS:
        (stage / program.binary).write_text(program.binary, encoding="utf-8")
    (stage / manifest.SHELF_DIRECTORY / "0123abcd").write_text("shelf", encoding="utf-8")
    for name in manifest.DOCUMENTS:
        (stage / name).write_text(name, encoding="utf-8")


class ArchiveEntries(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.stage = Path(scratch.name) / "stage"
        write_stage(self.stage)

    def test_lays_the_stage_out_as_upstream_lays_out_its_archives(self) -> None:
        entries = {entry.name: entry for entry in packaging.archive_entries(self.stage, PKGVER, ROOT)}
        self.assertEqual(
            sorted(entries),
            sorted(
                [
                    ROOT,
                    f"{ROOT}/blaze",
                    f"{ROOT}/blaze-{PKGVER}",
                    f"{ROOT}/blaze-fact-shim",
                    f"{ROOT}/blaze-launcher",
                    f"{ROOT}/toolchain",
                    f"{ROOT}/toolchain/0123abcd",
                    *(f"{ROOT}/{name}" for name in manifest.DOCUMENTS),
                ]
            ),
        )
        self.assertEqual(entries[f"{ROOT}/blaze"].link, f"blaze-{PKGVER}")
        self.assertEqual(entries[f"{ROOT}/blaze-{PKGVER}"].source, self.stage / "blaze")

    def test_the_programs_are_executable_and_nothing_else_is(self) -> None:
        executable = [entry.name for entry in packaging.archive_entries(self.stage, PKGVER, ROOT) if entry.executable]
        self.assertEqual(
            sorted(executable), [f"{ROOT}/blaze-{PKGVER}", f"{ROOT}/blaze-fact-shim", f"{ROOT}/blaze-launcher"]
        )

    def test_entries_are_sorted_by_name(self) -> None:
        names = [entry.name for entry in packaging.archive_entries(self.stage, PKGVER, ROOT)]
        self.assertEqual(names, sorted(names))

    def test_a_stage_missing_a_program_is_refused(self) -> None:
        (self.stage / "blaze-launcher").unlink()
        with self.assertRaises(SystemExit):
            packaging.archive_entries(self.stage, PKGVER, ROOT)

    def test_a_link_in_the_stage_is_refused(self) -> None:
        (self.stage / "extra").symlink_to("blaze")
        with self.assertRaises(SystemExit):
            packaging.archive_entries(self.stage, PKGVER, ROOT)


class WriteArchive(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.scratch = Path(scratch.name)
        self.stage = self.scratch / "stage"
        write_stage(self.stage)

    def write(self, name: str) -> Path:
        destination = self.scratch / name
        packaging.write_archive(packaging.archive_entries(self.stage, PKGVER, ROOT), destination, EPOCH)
        return destination

    def test_two_archives_of_one_stage_are_the_same_bytes_whatever_the_disk_says(self) -> None:
        first = self.write("first.tar.xz")
        for path in self.stage.rglob("*"):
            path.touch()
        (self.stage / "blaze").chmod(0o700)
        self.assertEqual(sha256_of(first), sha256_of(self.write("second.tar.xz")))

    def test_members_carry_the_epoch_no_owner_and_one_of_two_modes(self) -> None:
        with tarfile.open(self.write("archive.tar.xz"), "r:xz") as archive:
            for member in archive.getmembers():
                with self.subTest(member.name):
                    self.assertEqual(
                        (member.mtime, member.uid, member.gid, member.uname, member.gname), (EPOCH, 0, 0, "", "")
                    )
                    if member.isfile():
                        self.assertIn(member.mode, (0o644, 0o755))
