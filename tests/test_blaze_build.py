"""Which built programs the release may ship, judged as upstream's release build judges its own."""

from __future__ import annotations

import unittest
from dataclasses import replace
from pathlib import Path

from lib import blaze_build, layout, manifest
from lib.elf_needs import Needs
from lib.release import Pins, Release

SHIPPABLE = Needs(
    elf_class="ELF64",
    machine="Advanced Micro Devices X86-64",
    glibc="2.34",
    libraries=("libc.so.6",),
    undefined=("getenv@GLIBC_2.2.5", "strtol@GLIBC_2.2.5"),
)


class Problems(unittest.TestCase):
    def test_an_x86_64_program_that_starts_on_glibc_2_34_has_none(self) -> None:
        self.assertEqual(blaze_build.problems(SHIPPABLE), [])
        self.assertEqual(blaze_build.problems(replace(SHIPPABLE, glibc="2.17")), [])

    def test_a_program_that_names_no_glibc_version_has_none(self) -> None:
        self.assertEqual(blaze_build.problems(replace(SHIPPABLE, glibc=None, undefined=("getenv", "strtol"))), [])

    def test_a_program_for_another_machine_or_class(self) -> None:
        for needs in (replace(SHIPPABLE, machine="AArch64"), replace(SHIPPABLE, elf_class="ELF32")):
            with self.subTest(needs):
                self.assertEqual(len(blaze_build.problems(needs)), 1)

    def test_a_program_that_needs_a_newer_glibc_compared_as_numbers(self) -> None:
        for glibc in ("2.35", "2.100", "3.0"):
            with self.subTest(glibc):
                self.assertEqual(len(blaze_build.problems(replace(SHIPPABLE, glibc=glibc))), 1)

    def test_a_program_that_imports_a_c23_variant(self) -> None:
        needs = replace(SHIPPABLE, undefined=(*SHIPPABLE.undefined, "__isoc23_strtol@GLIBC_2.38"))
        found = blaze_build.problems(needs)
        self.assertEqual(len(found), 1)
        self.assertIn("__isoc23_strtol", found[0])


class PinnedManifest(unittest.TestCase):
    DIGEST = "181509ff06fed6bdfcfdac11622c1724289448b7811f6e95fb0e8eb06be693e7"

    def test_the_digest_on_its_line(self) -> None:
        self.assertEqual(blaze_build.pinned_manifest(f"{self.DIGEST}\n"), self.DIGEST)

    def test_anything_but_one_lowercase_digest(self) -> None:
        for text in ("", "\n", self.DIGEST[:-1], self.DIGEST.upper(), f"{self.DIGEST} {self.DIGEST}", "../toolchain"):
            with self.subTest(text):
                self.assertIsNone(blaze_build.pinned_manifest(text))


class Environment(unittest.TestCase):
    PLAN = layout.Layout(
        repo=Path("/repo"),
        release=Release("0.20261208.0", "0"),
        pins=Pins("0" * 40, "0" * 64),
        build_root=Path("/build-root"),
        blaze_repo="https://example.invalid/blaze",
        blaze_releases="https://example.invalid/releases",
    )

    def test_blaze_home_is_the_one_beneath_home(self) -> None:
        """`blaze` reads its shelf from beneath `HOME` and the rest of its home
        from `BLAZE_HOME`, so the two have to name one directory."""
        variables = blaze_build.environment(self.PLAN)
        self.assertEqual(Path(variables["BLAZE_HOME"]), Path(variables["HOME"]) / manifest.HOME_DIRECTORY)

    def test_the_cache_holds_what_blaze_computes_and_not_what_the_bootstrap_installs(self) -> None:
        """The bootstrap step installs the programs and the shelf over a restored
        cache, so a cached copy of either is stored, restored and then replaced."""
        home = blaze_build.environment(self.PLAN)["BLAZE_HOME"]
        for directory in self.PLAN.cached:
            with self.subTest(directory):
                self.assertEqual(directory.parent, Path(home))
                self.assertNotIn(directory.name, ("bin", manifest.SHELF_DIRECTORY))

    def test_both_are_in_the_build_root(self) -> None:
        variables = blaze_build.environment(self.PLAN)
        self.assertTrue(Path(variables["HOME"]).is_relative_to(self.PLAN.build_root))
        self.assertTrue(variables["PATH"].startswith(f"{variables['BLAZE_HOME']}/bin"))
