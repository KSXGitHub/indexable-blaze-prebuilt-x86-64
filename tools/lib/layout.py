"""Where the build puts things, and which release it is building.

The build directory is an input to the build rather than scratch space, because
a compiler may write the paths it was given into what it produces. Building at
one fixed path on every machine leaves nothing of that kind to differ, which is
why `build_root` has a fixed default rather than a temporary directory.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from . import manifest, release
from .gitcmd import git_output
from .release import Pins, Release

# Not a temporary directory despite living under /var/tmp: the path is fixed
# on purpose and shared between runs.
BUILD_ROOT_DEFAULT = Path("/var/tmp/indexable-blaze-prebuilt-x86-64")  # noqa: S108
BLAZE_REPO_DEFAULT = "https://github.com/indexable-inc/blaze"
BLAZE_RELEASES_DEFAULT = f"{BLAZE_REPO_DEFAULT}/releases/download"

CACHED_DIRECTORIES = (
    "store",
    "sources",
    "proc-macro",
    "build-script",
    "native-code-v1",
    "native-sysroot-v1",
    "warm-toolchain",
    "c-cache",
    "sdk-answers",
    "pgo",
)
"""What `blaze` computes into its home, which the build cache carries from one
run to the next: the list upstream's own `.github/actions/blaze` restores and
saves. The programs and the shelf are left out, because the bootstrap step
installs them again in seconds, and so is the clang shelf, which upstream's
`ensure-clang.sh` fetches again in under two minutes."""


@dataclass(frozen=True)
class Layout:
    repo: Path
    """The checkout this build is driven from."""

    release: Release
    """What `pkgver` and `pkgrel` say."""

    pins: Pins
    """What `upstream-commit` and `bootstrap-sha256` say."""

    build_root: Path
    """Holds the Blaze checkout, the bootstrap and the home directory the build runs `blaze` in."""

    blaze_repo: str
    """Where the Blaze source is fetched from."""

    blaze_releases: str
    """Where upstream's release assets are downloaded from: `<it>/v<pkgver>/<asset>`."""

    @property
    def version_root(self) -> Path:
        """Named after `pkgver` alone, so every build revision of one version builds at one path."""
        return self.build_root / f"v{self.release.pkgver}"

    @property
    def source(self) -> Path:
        """The Blaze checkout, at the commit this release is built from."""
        return self.version_root / "src"

    @property
    def bootstrap_archive(self) -> Path:
        """Upstream's ARM64 archive, as downloaded."""
        return self.version_root / manifest.bootstrap_name(self.release.pkgver)

    @property
    def bootstrap_url(self) -> str:
        return f"{self.blaze_releases}/{self.release.upstream_tag}/{manifest.bootstrap_name(self.release.pkgver)}"

    @property
    def bootstrap(self) -> Path:
        """The one directory upstream's ARM64 archive holds, unpacked."""
        return self.version_root / "bootstrap"

    @property
    def home(self) -> Path:
        """`HOME` while the build runs, so that every part of `blaze`'s home is in the build root."""
        return self.version_root / "home"

    @property
    def blaze_home(self) -> Path:
        """`BLAZE_HOME` while the build runs: the bootstrap's programs, its shelf, and what `blaze` stores."""
        return self.home / manifest.HOME_DIRECTORY

    @property
    def cached(self) -> tuple[Path, ...]:
        """The directories the build cache carries from one run to the next."""
        return tuple(self.blaze_home / name for name in CACHED_DIRECTORIES)

    @property
    def stage(self) -> Path:
        """Where the build assembles its tree before packaging."""
        return self.repo / "build"

    @property
    def blaze_stage(self) -> Path:
        return self.stage / manifest.STAGED

    @property
    def dist(self) -> Path:
        """What gets uploaded."""
        return self.repo / "dist"

    def source_date_epoch(self) -> int:
        """The upstream commit's committer date, which every mtime in the archive gets.

        It depends on the upstream commit alone, so it does not move between
        build revisions of one version.
        """
        return int(git_output(["log", "-1", "--format=%ct"], cwd=self.source).strip())


def repository_root() -> Path:
    """The checkout this module lives in, found by climbing out of `tools/lib`.

    The climb is checked rather than trusted: moving this module without
    changing the count would otherwise read `pkgver` from the wrong directory,
    or from none, and the failure would arrive somewhere else.
    """
    root = Path(__file__).resolve().parents[2]
    if not (root / release.PKGVER_FILE).is_file():
        raise release.ReleaseError(
            f"{root} holds no {release.PKGVER_FILE}; this module has moved and the climb out of it has not"
        )
    return root


def read(repo: Path | None = None) -> Layout:
    root = repository_root() if repo is None else repo
    configured_root = os.environ.get("BUILD_ROOT")
    return Layout(
        repo=root,
        release=release.read_release(root),
        pins=release.read_pins(root),
        build_root=Path(configured_root) if configured_root else BUILD_ROOT_DEFAULT,
        blaze_repo=os.environ.get("BLAZE_REPO") or BLAZE_REPO_DEFAULT,
        blaze_releases=os.environ.get("BLAZE_RELEASES") or BLAZE_RELEASES_DEFAULT,
    )
