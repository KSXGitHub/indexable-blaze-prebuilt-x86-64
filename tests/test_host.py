"""Which target triple a machine is, which decides where the build and the smoke test may run."""

from __future__ import annotations

import unittest

from lib.host import host_target


class HostTarget(unittest.TestCase):
    def test_names_a_linux_machine_under_either_spelling(self) -> None:
        self.assertEqual(host_target("aarch64", "linux"), "aarch64-unknown-linux-gnu")
        self.assertEqual(host_target("arm64", "linux"), "aarch64-unknown-linux-gnu")
        self.assertEqual(host_target("AMD64", "linux"), "x86_64-unknown-linux-gnu")

    def test_another_system_is_no_target_the_build_knows(self) -> None:
        self.assertIsNone(host_target("arm64", "darwin"))
