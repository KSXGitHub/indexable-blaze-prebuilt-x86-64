"""Rendering the body of a GitHub release from the metadata the build wrote.

These are not release notes and do not try to be. Nothing here narrates a
change: what changed upstream belongs to Blaze and is reached through the
upstream release this body links, and what changed between two build revisions
of one version is in this repository's commit log. What a consumer cannot get
anywhere else is an inventory, and that is what this renders: the archive, what
the programs need from the machine, how to install them, what the build read,
and how to check what was downloaded.
"""

from __future__ import annotations

from typing import Any

from . import manifest
from .blaze_build import GLIBC_CEILING

BLAZE_REPOSITORY = "https://github.com/indexable-inc/blaze"


def human_size(size: int) -> str:
    """A size a reader can compare at a glance, in the unit that suits it."""
    return f"{size / 1e6:.1f} MB" if size >= 1_000_000 else f"{size / 1e3:.0f} kB"


def paragraph(*sentences: str) -> str:
    """One paragraph of the body, out of the fragments it is wrapped into here.

    GitHub renders a release body the way it renders a comment, where a newline
    inside a paragraph is a hard line break and reaches the page as a `<br>`. A
    paragraph therefore has to arrive as a single line, and joining the
    fragments is what lets the source stay wrapped while the output is not.
    """
    return " ".join(sentences)


def needs_paragraph(metadata: dict[str, Any], libraries: str) -> str:
    """What the programs ask of the machine, as `release.json` records it."""
    if metadata["glibc"] is None:
        return paragraph(
            f"The programs run on `{metadata['target']}` and load {libraries}.",
            "`blaze` links them without glibc symbol versions, so they name no glibc version of their own;",
            f"upstream supports glibc {GLIBC_CEILING} or newer.",
        )
    return paragraph(
        f"The programs run on `{metadata['target']}` with glibc {metadata['glibc']} or newer,",
        f"and load {libraries}.",
    )


def render(metadata: dict[str, Any]) -> str:
    """The markdown body of one release.

    Each element of `lines` is one line of the output, so prose goes through
    `paragraph` and a bare string is something that has to stand on a line of
    its own: a heading, a table row, a bullet, a fence or a blank.
    """
    commit = metadata["blaze_commit"]
    pkgver = metadata["pkgver"]
    tag = metadata["tag"]
    archive = metadata["archive"]
    bootstrap = metadata["bootstrap"]
    upstream_release = f"{BLAZE_REPOSITORY}/releases/tag/v{pkgver}"
    libraries = ", ".join(f"`{library}`" for library in metadata["libraries"])
    programs = ", ".join(f"`{program}`" for program in archive["programs"])
    lines = [
        paragraph(
            f"Blaze [{pkgver}]({upstream_release}) for `{metadata['target']}`,",
            f"built from commit [`{commit}`]({BLAZE_REPOSITORY}/commit/{commit}).",
            f"`pkgver` {pkgver}, `pkgrel` {metadata['pkgrel']}.",
        ),
        "",
        "| asset | size | holds |",
        "| --- | --- | --- |",
        paragraph(
            f"| `{archive['file']}` | {human_size(archive['size'])} |",
            f"{programs}, and the toolchain shelf in `{archive['shelf']}/`,",
            "in the layout of upstream's own archives. |",
        ),
        "",
        needs_paragraph(metadata, libraries),
        "",
        "## Installing",
        "",
        "```bash",
        f"curl -fsSLO https://github.com/{metadata['repository']}/releases/download/{tag}/{manifest.INSTALLER}",
        f"python3 {manifest.INSTALLER}",
        'export PATH="$HOME/.blaze/bin:$PATH"',
        "```",
        "",
        paragraph(
            f"The `{manifest.INSTALLER}` uploaded here installs `{tag}`.",
            "Passing `--release latest` asks for the newest release instead.",
            "It installs into `$BLAZE_HOME`, else `~/.blaze`, where upstream's installer",
            "puts Blaze and where `blaze` looks, and `--home` names another directory.",
        ),
        "",
        paragraph(
            "Upstream's own installer takes the archive too, because it is laid out as",
            "upstream's archives are:",
        ),
        "",
        "```bash",
        f"curl -fsSLO https://github.com/{metadata['repository']}/releases/download/{tag}/{archive['file']}",
        f"curl -fsSL https://ix.dev/blaze | BLAZE_ARCHIVE={archive['file']} sh",
        "```",
        "",
        "## Build inputs",
        "",
        f"- Blaze commit: `{commit}`, which upstream tags `v{pkgver}`",
        f"- Compiled by upstream's `{bootstrap['file']}`, SHA-256 `{bootstrap['sha256']}`",
        f"- `SOURCE_DATE_EPOCH`: `{metadata['source_date_epoch']}`",
        "",
        paragraph(
            f"`{manifest.CHECKSUMS}` holds the checksum of the archive and of",
            f"`{manifest.INSTALLER}`, in the format `sha256sum --check` reads.",
            f"`{manifest.RELEASE_METADATA}` describes the same archive, and is what",
            f"`{manifest.INSTALLER}` reads to find it.",
        ),
        "",
        paragraph(
            "Every uploaded file also has a GitHub build provenance attestation. It records",
            "the workflow run that produced the file, and is bound to the file's digest",
            "rather than its name, so a renamed download still verifies:",
        ),
        "",
        "```bash",
        f"gh attestation verify <file> --repo {metadata['repository']}",
        "```",
    ]
    return "\n".join(lines) + "\n"
