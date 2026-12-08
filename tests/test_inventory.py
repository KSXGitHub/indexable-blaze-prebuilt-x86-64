"""The release body, and the one thing about it no other check would notice.

GitHub renders a release body the way it renders a comment, so a newline inside
a paragraph reaches the page as a `<br>`. Wrapping the prose in the source is
what puts one there, and nothing about the markdown looks wrong until it is
rendered, which is after the release exists.
"""

from __future__ import annotations

import unittest
from typing import Any

from lib import inventory, layout, manifest
from test_installer_pin import load

FENCE = "```"
OWN_LINE = ("|", "-", "#", ">")
"""What markdown already gives a line of its own: a table row, a bullet, a
heading, a blockquote. GitHub joins neither of these to the line before it."""

METADATA: dict[str, Any] = {
    "pkgver": "0.20261208.0",
    "pkgrel": "1",
    "tag": "0.20261208.0-1",
    "target": "x86_64-unknown-linux-gnu",
    "blaze_commit": "33f1976428f7b2e15b2f8507ca2c858fed082a88",
    "bootstrap": {
        "file": "blaze-v0.20261208.0-aarch64-unknown-linux-gnu.tar.xz",
        "sha256": "7c04290a85b3dbc4fe3a9cffba6cf33e13042976e828eda8cbb73eca14fbb9c6",
    },
    "source_date_epoch": 1796688000,
    "glibc": "2.34",
    "libraries": ["libm.so.6", "libc.so.6"],
    "repository": "owner/name",
    "archive": {
        "file": "blaze-0.20261208.0-1-x86_64-unknown-linux-gnu.tar.xz",
        "root": "blaze-0.20261208.0-1-x86_64-unknown-linux-gnu",
        "programs": ["blaze-0.20261208.0", "blaze-fact-shim", "blaze-launcher"],
        "links": {"blaze": "blaze-0.20261208.0"},
        "shelf": "toolchain",
        "size": 88_100_000,
        "sha256": "0" * 64,
    },
}


def hard_line_breaks(body: str) -> list[str]:
    """Every line GitHub would join to the line above it with a `<br>`."""
    found: list[str] = []
    inside_fence = False
    after_prose = False
    for line in body.splitlines():
        if line.startswith(FENCE):
            inside_fence = not inside_fence
            after_prose = False
            continue
        is_prose = not inside_fence and bool(line.strip()) and not line.startswith(OWN_LINE)
        if is_prose and after_prose:
            found.append(line)
        after_prose = is_prose
    return found


class Paragraph(unittest.TestCase):
    def test_joins_its_fragments_with_one_space(self) -> None:
        self.assertEqual(inventory.paragraph("one", "two", "three"), "one two three")

    def test_one_fragment_is_the_paragraph(self) -> None:
        self.assertEqual(inventory.paragraph("alone"), "alone")


class HumanSize(unittest.TestCase):
    def test_counts_a_small_file_in_kilobytes(self) -> None:
        self.assertEqual(inventory.human_size(873_000), "873 kB")

    def test_counts_a_large_file_in_megabytes(self) -> None:
        self.assertEqual(inventory.human_size(10_900_000), "10.9 MB")

    def test_a_megabyte_is_where_the_unit_changes(self) -> None:
        self.assertEqual(inventory.human_size(1_000_000), "1.0 MB")


class Render(unittest.TestCase):
    def test_no_paragraph_carries_a_hard_line_break(self) -> None:
        broken = hard_line_breaks(inventory.render(METADATA))
        self.assertEqual(broken, [], f"these lines would render behind a <br>: {broken}")

    def test_the_table_holds_one_row_for_the_archive(self) -> None:
        rows = [line for line in inventory.render(METADATA).splitlines() if line.startswith("| `")]
        self.assertEqual(len(rows), 1)
        self.assertIn(METADATA["archive"]["file"], rows[0])

    def test_states_what_the_programs_need_from_the_machine(self) -> None:
        body = inventory.render(METADATA)
        self.assertIn("glibc 2.34 or newer", body)
        self.assertIn("`libm.so.6`, `libc.so.6`", body)

    def test_says_that_programs_without_symbol_versions_name_no_glibc_version(self) -> None:
        body = inventory.render({**METADATA, "glibc": None})
        self.assertEqual(hard_line_breaks(body), [])
        self.assertIn("name no glibc version", body)
        self.assertIn("glibc 2.34 or newer", body)
        self.assertIn("`libm.so.6`, `libc.so.6`", body)
        self.assertNotIn("None", body)

    def test_puts_on_path_the_directory_the_installer_installs_into(self) -> None:
        installer = load(layout.repository_root() / manifest.INSTALLER)
        directory = f"$HOME/{installer.HOME_DEFAULT}/bin"
        self.assertIn(f'export PATH="{directory}:$PATH"', inventory.render(METADATA))

    def test_names_the_upstream_release_and_the_bootstrap_it_was_built_with(self) -> None:
        body = inventory.render(METADATA)
        self.assertIn("https://github.com/indexable-inc/blaze/releases/tag/v0.20261208.0", body)
        self.assertIn(METADATA["bootstrap"]["sha256"], body)

    def test_the_body_ends_with_one_newline(self) -> None:
        body = inventory.render(METADATA)
        self.assertTrue(body.endswith("```\n"))
        self.assertFalse(body.endswith("\n\n"))
