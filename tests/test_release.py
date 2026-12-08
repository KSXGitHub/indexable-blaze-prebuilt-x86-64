"""The release identifier and the pinned inputs: what the four release files may hold, and the tag they form."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from lib import layout, release
from lib.release import ReleaseError

COMMIT = "33f1976428f7b2e15b2f8507ca2c858fed082a88"
DIGEST = "7c04290a85b3dbc4fe3a9cffba6cf33e13042976e828eda8cbb73eca14fbb9c6"


class Validate(unittest.TestCase):
    def test_accepts_a_triple_and_a_non_negative_revision(self) -> None:
        self.assertEqual(release.validate("0.20261208.0", "0"), release.Release(pkgver="0.20261208.0", pkgrel="0"))
        self.assertEqual(release.validate("0.20261208.0", "10").pkgrel, "10")
        self.assertEqual(release.validate("1.2.3", "0").pkgver, "1.2.3")

    def test_rejects_a_pkgver_of_another_shape(self) -> None:
        for pkgver in (
            "v0.20261208.0",
            "0.20261208",
            "0.2",
            "0.20261208.0.1",
            "0.020261208.0",
            "0.20261208.0-rc",
            "20261202.dec2c5b",
            "",
        ):
            with self.subTest(pkgver), self.assertRaises(ReleaseError):
                release.validate(pkgver, "0")

    def test_rejects_a_pkgrel_with_a_leading_zero_or_a_sign(self) -> None:
        for pkgrel in ("01", "-1", "+1", "1.0", ""):
            with self.subTest(pkgrel), self.assertRaises(ReleaseError):
                release.validate("0.20261208.0", pkgrel)


class ValidatePins(unittest.TestCase):
    def test_accepts_a_full_commit_id_and_a_full_digest(self) -> None:
        self.assertEqual(
            release.validate_pins(COMMIT, DIGEST), release.Pins(upstream_commit=COMMIT, bootstrap_sha256=DIGEST)
        )

    def test_rejects_a_commit_id_that_is_not_full_and_lowercase(self) -> None:
        for commit in ("33f1976", COMMIT.upper(), COMMIT + "0", f" {COMMIT}", DIGEST):
            with self.subTest(commit), self.assertRaises(ReleaseError):
                release.validate_pins(commit, DIGEST)

    def test_rejects_a_digest_that_is_not_full_and_lowercase(self) -> None:
        for digest in (DIGEST[:63], DIGEST.upper(), DIGEST + "0", COMMIT, f"sha256:{DIGEST}"):
            with self.subTest(digest), self.assertRaises(ReleaseError):
                release.validate_pins(COMMIT, digest)


class Identifiers(unittest.TestCase):
    def test_the_tag_joins_the_pair(self) -> None:
        self.assertEqual(release.Release(pkgver="0.20261208.0", pkgrel="2").tag, "0.20261208.0-2")

    def test_the_upstream_tag_prefixes_the_version_with_v(self) -> None:
        self.assertEqual(release.Release(pkgver="0.20261208.0", pkgrel="2").upstream_tag, "v0.20261208.0")


class ParseTag(unittest.TestCase):
    def test_splits_at_the_last_hyphen(self) -> None:
        self.assertEqual(release.parse_tag("0.20261208.0-2"), release.Release(pkgver="0.20261208.0", pkgrel="2"))

    def test_rejects_a_tag_with_no_revision(self) -> None:
        with self.assertRaises(ReleaseError):
            release.parse_tag("0.20261208.0")

    def test_rejects_a_tag_whose_halves_do_not_validate(self) -> None:
        for tag in ("v0.20261208.0-2", "0.20261208.0-02", "master-1", "20261202.dec2c5b-0"):
            with self.subTest(tag), self.assertRaises(ReleaseError):
                release.parse_tag(tag)


class StripRefPrefix(unittest.TestCase):
    def test_reduces_a_tag_ref_to_the_tag(self) -> None:
        self.assertEqual(release.strip_ref_prefix("refs/tags/0.20261208.0-1"), "0.20261208.0-1")

    def test_leaves_anything_else_alone(self) -> None:
        self.assertEqual(release.strip_ref_prefix("0.20261208.0-1"), "0.20261208.0-1")
        self.assertEqual(release.strip_ref_prefix("refs/heads/master"), "refs/heads/master")


class ReadRelease(unittest.TestCase):
    def test_reads_a_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            for name, content in (
                (release.PKGVER_FILE, "0.20261208.0"),
                (release.PKGREL_FILE, "3"),
                (release.UPSTREAM_COMMIT_FILE, COMMIT),
                (release.BOOTSTRAP_SHA256_FILE, DIGEST),
            ):
                (root / name).write_text(f"{content}\n", encoding="utf-8")
            self.assertEqual(release.read_release(root).tag, "0.20261208.0-3")
            self.assertEqual(release.read_pins(root), release.Pins(upstream_commit=COMMIT, bootstrap_sha256=DIGEST))

    def test_requires_one_line_ending_in_a_newline(self) -> None:
        for content in ("0.20261208.0", "0.20261208.0\n\n", " 0.20261208.0\n", "a\nb\n"):
            with self.subTest(content), tempfile.TemporaryDirectory() as scratch:
                root = Path(scratch)
                (root / release.PKGVER_FILE).write_text(content, encoding="utf-8")
                with self.assertRaises(ReleaseError):
                    release.read_file(root, release.PKGVER_FILE)

    def test_reports_a_file_that_is_not_there(self) -> None:
        with tempfile.TemporaryDirectory() as scratch, self.assertRaises(ReleaseError):
            release.read_file(Path(scratch), release.PKGVER_FILE)


class Checkout(unittest.TestCase):
    """The files this repository holds, which every build and every hook reads."""

    def test_the_checkout_holds_a_release_and_its_pins(self) -> None:
        root = layout.repository_root()
        release.read_release(root)
        release.read_pins(root)
