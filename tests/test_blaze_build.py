"""Which built programs the release may ship, judged as upstream's release build judges its own."""

from __future__ import annotations

import unittest
from dataclasses import replace

from lib import blaze_build
from lib.elf_needs import Needs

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
