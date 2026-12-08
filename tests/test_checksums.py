"""Reading what `sha256sum` writes, which `just bump` reads off upstream and the reproducibility check off a release."""

from __future__ import annotations

import unittest

from lib.checksums import ChecksumsError, parse_checksums

DIGEST = "7c04290a85b3dbc4fe3a9cffba6cf33e13042976e828eda8cbb73eca14fbb9c6"
NAME = "blaze-v0.20261208.0-aarch64-unknown-linux-gnu.tar.xz"


class ParseChecksums(unittest.TestCase):
    def test_reads_a_name_after_either_separator_sha256sum_writes(self) -> None:
        self.assertEqual(parse_checksums(f"{DIGEST}  {NAME}\n"), {NAME: DIGEST})
        self.assertEqual(parse_checksums(f"{DIGEST} *{NAME}\n"), {NAME: DIGEST})

    def test_passes_over_blank_lines(self) -> None:
        self.assertEqual(parse_checksums(f"\n{DIGEST}  {NAME}\n\n"), {NAME: DIGEST})

    def test_a_name_holding_spaces_is_kept_whole(self) -> None:
        self.assertEqual(parse_checksums(f"{DIGEST}  a b\n"), {"a b": DIGEST})

    def test_refuses_a_line_it_cannot_read(self) -> None:
        for line in (f"{DIGEST[:63]}  {NAME}", f"{DIGEST} {NAME}", f"{DIGEST}  ", f"{DIGEST.upper()}  {NAME}"):
            with self.subTest(line), self.assertRaises(ChecksumsError):
                parse_checksums(f"{line}\n")

    def test_refuses_a_file_that_lists_nothing(self) -> None:
        with self.assertRaises(ChecksumsError):
            parse_checksums("\n")
