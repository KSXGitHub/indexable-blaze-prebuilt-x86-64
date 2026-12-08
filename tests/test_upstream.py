"""Reading the commit a tag names out of `git ls-remote`."""

from __future__ import annotations

import unittest

from lib import upstream

COMMIT = "33f1976428f7b2e15b2f8507ca2c858fed082a88"
OTHER = "53351813463075a2b6063d8740b912b7104bc1c8"
TAG_OBJECT = "e8cb16352853edaae9ddf2709ae635a28d876353"


class CommitNamed(unittest.TestCase):
    def test_finds_the_commit_of_the_ref_asked_for(self) -> None:
        listing = f"{OTHER}\trefs/tags/v0.20261203.1\n{COMMIT}\trefs/tags/v0.20261208.0\n"
        self.assertEqual(upstream.commit_named(listing, "refs/tags/v0.20261208.0"), COMMIT)

    def test_a_ref_that_only_begins_with_the_one_asked_for_is_another_ref(self) -> None:
        listing = f"{OTHER}\trefs/tags/v0.20261208.0-rc\n"
        self.assertIsNone(upstream.commit_named(listing, "refs/tags/v0.20261208.0"))

    def test_answers_with_nothing_for_an_empty_listing(self) -> None:
        self.assertIsNone(upstream.commit_named("", "refs/tags/v0.20261208.0"))

    def test_passes_over_a_line_that_does_not_start_with_a_full_commit_id(self) -> None:
        listing = f"{COMMIT[:7]}\trefs/tags/v0.20261208.0\n{COMMIT} refs/tags/v0.20261208.0\n"
        self.assertIsNone(upstream.commit_named(listing, "refs/tags/v0.20261208.0"))


class TagCommit(unittest.TestCase):
    def test_a_lightweight_tag_names_its_commit(self) -> None:
        listing = f"{COMMIT}\trefs/tags/v0.20261208.0\n"
        self.assertEqual(upstream.tag_commit(listing, "v0.20261208.0"), COMMIT)

    def test_an_annotated_tag_names_the_commit_it_peels_to_rather_than_itself(self) -> None:
        # git lists the tag object before the commit it points at.
        listing = f"{TAG_OBJECT}\trefs/tags/v0.20261208.0\n{COMMIT}\trefs/tags/v0.20261208.0^{{}}\n"
        self.assertEqual(upstream.tag_commit(listing, "v0.20261208.0"), COMMIT)

    def test_a_tag_not_listed_names_nothing(self) -> None:
        listing = f"{OTHER}\trefs/tags/v0.20261203.1\n"
        self.assertIsNone(upstream.tag_commit(listing, "v0.20261208.0"))
