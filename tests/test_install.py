"""`install.py` against a release the packaging step writes, which is the only way to reach either without a build.

The installer ships alone and is run by people who never see this repository,
so what it does to their directories is pinned here: where each file of the
archive goes, what a second release does to the first, and what an archive
that does not check out leaves behind. The release it installs is written by
`tools/lib/packaging.py` from a staging tree of stand-in programs, so a change
to what the packaging step writes that the installer does not read fails here.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import ModuleType
from unittest import mock

from lib import layout, manifest, packaging
from lib.release import Pins, Release
from test_installer_pin import load

SHELF_FILES = ("0123abcd", "4567ef01")
"""Stand-ins for the shelf's content-addressed files."""

FIXED_DATE = "2026-12-08T00:00:00+00:00"


def git(*arguments: str, cwd: Path) -> str:
    environment = {**os.environ, "GIT_AUTHOR_DATE": FIXED_DATE, "GIT_COMMITTER_DATE": FIXED_DATE}
    return subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", *arguments],
        cwd=cwd,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def program_text(name: str, pkgver: str) -> str:
    return f"#!/bin/sh\necho {name} {pkgver}\n"


def write_release(root: Path, pkgver: str) -> Path:
    """Package a stand-in build of `pkgver` with the packaging step, and return the directory it wrote."""
    repo = root / f"repo-{pkgver}"
    repo.mkdir(parents=True)
    shutil.copyfile(layout.repository_root() / manifest.INSTALLER, repo / manifest.INSTALLER)
    build_root = root / f"build-{pkgver}"
    source = build_root / f"v{pkgver}" / "src"
    source.mkdir(parents=True)
    git("init", "--quiet", cwd=source)
    git("commit", "--quiet", "--allow-empty", "--message", "upstream", cwd=source)
    commit = git("rev-parse", "HEAD", cwd=source).strip()
    plan = layout.Layout(
        repo=repo,
        release=Release(pkgver=pkgver, pkgrel="0"),
        pins=Pins(upstream_commit=commit, bootstrap_sha256="0" * 64),
        build_root=build_root,
        blaze_repo="",
        blaze_releases="",
    )
    stage = plan.blaze_stage
    (stage / manifest.SHELF_DIRECTORY).mkdir(parents=True)
    for program in manifest.PROGRAMS:
        (stage / program.binary).write_text(program_text(program.binary, pkgver), encoding="utf-8")
    for name in SHELF_FILES:
        (stage / manifest.SHELF_DIRECTORY / name).write_text(name, encoding="utf-8")
    for name in manifest.DOCUMENTS:
        (stage / name).write_text(name, encoding="utf-8")
    # The stand-in programs are shell scripts, which `readelf` has nothing to say about.
    with mock.patch.object(packaging, "what_programs_need", return_value=("2.34", ["libc.so.6"])):
        return packaging.write_archives(plan)


class Install(unittest.TestCase):
    installer: ModuleType

    @classmethod
    def setUpClass(cls) -> None:
        cls.installer = load(layout.repository_root() / manifest.INSTALLER)

    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.home = self.root / "home"
        # The release these tests write is for the machine CI runs on, so the
        # platform check is taken out of them and tested on its own.
        patch = mock.patch.object(self.installer, "check_platform")
        patch.start()
        self.addCleanup(patch.stop)

    def install(self, release: Path) -> None:
        with redirect_stderr(io.StringIO()):
            self.assertEqual(self.installer.main(["--from-dir", str(release), "--home", str(self.home)]), 0)

    def run_blaze(self) -> str:
        return subprocess.run([self.home / "bin" / "blaze"], check=True, capture_output=True, text=True).stdout

    def test_puts_the_programs_the_link_and_the_shelf_where_blaze_reads_them(self) -> None:
        self.install(write_release(self.root, "0.20261208.0"))
        programs = self.home / "bin"
        self.assertEqual(os.readlink(programs / "blaze"), "blaze-0.20261208.0")
        self.assertEqual(self.run_blaze(), "blaze 0.20261208.0\n")
        for name in ("blaze-0.20261208.0", "blaze-launcher", "blaze-fact-shim"):
            with self.subTest(name):
                self.assertEqual(stat.S_IMODE((programs / name).stat().st_mode), 0o755)
        self.assertEqual(
            sorted(entry.name for entry in programs.iterdir()),
            ["blaze", "blaze-0.20261208.0", "blaze-fact-shim", "blaze-launcher"],
        )
        for name in SHELF_FILES:
            with self.subTest(name):
                shelved = self.home / "toolchain" / name
                self.assertEqual(shelved.read_text(encoding="utf-8"), name)
                self.assertEqual(stat.S_IMODE(shelved.stat().st_mode), 0o644)

    def test_a_home_made_here_is_private_to_the_user(self) -> None:
        self.install(write_release(self.root, "0.20261208.0"))
        self.assertEqual(stat.S_IMODE(self.home.stat().st_mode), 0o700)

    def test_a_second_release_takes_the_link_and_removes_the_compiler_the_first_installed(self) -> None:
        self.install(write_release(self.root, "0.20261208.0"))
        self.install(write_release(self.root, "0.20261209.1"))
        programs = self.home / "bin"
        self.assertEqual(os.readlink(programs / "blaze"), "blaze-0.20261209.1")
        self.assertFalse((programs / "blaze-0.20261208.0").exists())
        self.assertEqual(self.run_blaze(), "blaze 0.20261209.1\n")
        launcher = (programs / "blaze-launcher").read_text(encoding="utf-8")
        self.assertEqual(launcher, program_text("blaze-launcher", "0.20261209.1"))

    def test_a_shelf_file_already_there_is_left_alone(self) -> None:
        self.install(write_release(self.root, "0.20261208.0"))
        kept = self.home / "toolchain" / SHELF_FILES[0]
        kept.write_text("written by an earlier release", encoding="utf-8")
        self.install(write_release(self.root, "0.20261209.1"))
        self.assertEqual(kept.read_text(encoding="utf-8"), "written by an earlier release")

    def test_removes_the_default_an_earlier_update_left(self) -> None:
        self.home.mkdir(mode=0o700)
        (self.home / "default").write_text("0.20261203.1\n", encoding="utf-8")
        self.install(write_release(self.root, "0.20261208.0"))
        self.assertFalse((self.home / "default").exists())

    def test_refuses_a_home_other_users_can_write_to_and_writes_nothing_into_it(self) -> None:
        self.home.mkdir()
        self.home.chmod(0o775)
        release = write_release(self.root, "0.20261208.0")
        with redirect_stderr(io.StringIO()), self.assertRaises(self.installer.InstallError):
            self.installer.main(["--from-dir", str(release), "--home", str(self.home)])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_an_archive_that_does_not_match_its_checksum_installs_nothing(self) -> None:
        release = write_release(self.root, "0.20261208.0")
        tampered = release / manifest.archive_name("0.20261208.0-0")
        tampered.write_bytes(tampered.read_bytes() + b"\0")
        with redirect_stderr(io.StringIO()), self.assertRaises(self.installer.InstallError):
            self.installer.main(["--from-dir", str(release), "--home", str(self.home)])
        self.assertFalse((self.home / "bin").exists())

    def test_a_dry_run_writes_nothing(self) -> None:
        release = write_release(self.root, "0.20261208.0")
        with redirect_stderr(io.StringIO()):
            self.installer.main(["--from-dir", str(release), "--home", str(self.home), "--dry-run"])
        self.assertFalse(self.home.exists())


class ParseRelease(unittest.TestCase):
    """What `install.py` refuses in a `release.json`, before it reads anything else of the release."""

    installer: ModuleType

    @classmethod
    def setUpClass(cls) -> None:
        cls.installer = load(layout.repository_root() / manifest.INSTALLER)

    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        release = write_release(Path(scratch.name), "0.20261208.0")
        self.metadata = json.loads((release / manifest.RELEASE_METADATA).read_text(encoding="utf-8"))

    def parse(self) -> object:
        return self.installer.parse_release(json.dumps(self.metadata))

    def test_reads_what_the_packaging_step_writes(self) -> None:
        self.assertEqual(self.parse().archive.links, (("blaze", "blaze-0.20261208.0"),))  # type: ignore[attr-defined]

    def test_refuses_a_name_that_reaches_outside_its_directory(self) -> None:
        for key, value in (("root", "../elsewhere"), ("shelf", "a/b"), ("file", ".."), ("programs", ["../blaze"])):
            with self.subTest(key):
                original = self.metadata["archive"][key]
                self.metadata["archive"][key] = value
                with self.assertRaises(self.installer.InstallError):
                    self.parse()
                self.metadata["archive"][key] = original

    def test_reads_a_release_whose_programs_name_no_glibc_version(self) -> None:
        self.metadata["glibc"] = None
        self.assertIsNone(self.parse().glibc)  # type: ignore[attr-defined]

    def test_refuses_a_glibc_version_that_is_absent_or_not_a_string(self) -> None:
        for glibc in (2.34, ["2.34"]):
            with self.subTest(glibc):
                self.metadata["glibc"] = glibc
                with self.assertRaises(self.installer.InstallError):
                    self.parse()
        del self.metadata["glibc"]
        with self.assertRaises(self.installer.InstallError):
            self.parse()

    def test_refuses_a_link_to_something_that_is_not_one_of_the_programs(self) -> None:
        self.metadata["archive"]["links"] = {"blaze": "README.md"}
        with self.assertRaises(self.installer.InstallError):
            self.parse()


class CheckPlatform(unittest.TestCase):
    installer: ModuleType

    @classmethod
    def setUpClass(cls) -> None:
        cls.installer = load(layout.repository_root() / manifest.INSTALLER)

    def check(self, system: str, machine: str) -> None:
        with (
            mock.patch.object(self.installer.sys, "platform", system),
            mock.patch.object(self.installer.platform, "machine", return_value=machine),
        ):
            self.installer.check_platform(manifest.TARGET)

    def test_accepts_the_machine_the_target_names_under_either_spelling(self) -> None:
        self.check("linux", "x86_64")
        self.check("linux", "AMD64")

    def test_refuses_another_system_or_another_architecture(self) -> None:
        for system, machine in (("darwin", "x86_64"), ("linux", "aarch64"), ("win32", "AMD64")):
            with self.subTest(f"{system} {machine}"), self.assertRaises(self.installer.InstallError):
                self.check(system, machine)


class BlazeHome(unittest.TestCase):
    installer: ModuleType

    @classmethod
    def setUpClass(cls) -> None:
        cls.installer = load(layout.repository_root() / manifest.INSTALLER)

    def test_follows_blaze_home_else_the_one_under_the_user_home(self) -> None:
        with mock.patch.dict(os.environ, {"BLAZE_HOME": "/blaze"}):
            self.assertEqual(self.installer.blaze_home(None), Path("/blaze"))
        with mock.patch.dict(os.environ, {"BLAZE_HOME": ""}):
            self.assertEqual(self.installer.blaze_home(None), Path.home() / ".blaze")

    def test_defaults_to_the_home_blaze_reads_its_shelf_from(self) -> None:
        self.assertEqual(self.installer.HOME_DEFAULT, manifest.HOME_DIRECTORY)

    def test_an_explicit_directory_wins(self) -> None:
        with mock.patch.dict(os.environ, {"BLAZE_HOME": "/blaze"}):
            self.assertEqual(self.installer.blaze_home(Path("/x")), Path("/x"))
