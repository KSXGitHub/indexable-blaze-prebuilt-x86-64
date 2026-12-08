"""What the archive holds and what the release's files are named, which every other part of the release reads."""

from __future__ import annotations

import unittest

from lib import manifest

TAG = "0.20261208.0-1"


class Names(unittest.TestCase):
    def test_the_archive_is_its_one_directory_compressed(self) -> None:
        self.assertEqual(manifest.archive_root(TAG), f"blaze-{TAG}-x86_64-unknown-linux-gnu")
        self.assertEqual(manifest.archive_name(TAG), f"{manifest.archive_root(TAG)}.tar.xz")

    def test_the_bootstrap_is_named_as_upstream_names_its_arm64_archive(self) -> None:
        self.assertEqual(
            manifest.bootstrap_name("0.20261208.0"), "blaze-v0.20261208.0-aarch64-unknown-linux-gnu.tar.xz"
        )

    def test_the_compiler_is_stored_under_its_version(self) -> None:
        self.assertEqual(manifest.versioned_compiler("0.20261208.0"), "blaze-0.20261208.0")


class Programs(unittest.TestCase):
    """What an edit to the program list has to keep true."""

    def test_every_program_has_its_own_name(self) -> None:
        names = [program.binary for program in manifest.PROGRAMS]
        self.assertEqual(sorted(names), sorted(set(names)))

    def test_the_compiler_is_one_of_the_programs(self) -> None:
        self.assertIn(manifest.COMPILER, manifest.PROGRAMS)

    def test_no_program_takes_the_name_the_compiler_is_versioned_under(self) -> None:
        # The compiler's link and its versioned file sit beside every other
        # program, and one named like either would be overwritten.
        versioned = manifest.versioned_compiler("0.20261208.0")
        others = {program.binary for program in manifest.PROGRAMS if program != manifest.COMPILER}
        self.assertNotIn(versioned, others)
        self.assertNotIn(manifest.COMPILER.binary, others)

    def test_no_program_or_document_is_named_like_the_shelf(self) -> None:
        names = {program.binary for program in manifest.PROGRAMS} | set(manifest.DOCUMENTS)
        self.assertNotIn(manifest.SHELF_DIRECTORY, names)
