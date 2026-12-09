# indexable-blaze-prebuilt-x86-64

Prebuilt x86-64 Linux binaries of
[Blaze](https://github.com/indexable-inc/blaze), indexable's Rust compiler for
AI agents, built from upstream's own releases. They are published as the assets
of a [GitHub
release](https://github.com/KSXGitHub/indexable-blaze-prebuilt-x86-64/releases).

Upstream documents x86-64 Linux as a supported platform, but its recent
releases carry an archive for ARM64 Linux only. Upstream builds every target by
cross-compiling with its own ARM64 `blaze`. Each release here does the same:
it takes upstream's published ARM64 archive of one version, compiles the
source of that version's tag for x86-64 with it, and lays the result out as
upstream lays out its own archives, so upstream's installer takes it as well.

## How a release is named

A release is named `<version>-<build revision>`, such as `0.20261208.0-0`. The
first part is the upstream release it was built from, whose tag is
`v0.20261208.0`. The second part counts the builds of that same version, and
goes up when the packaging changes while the version does not. The release
notes and `release.json` carry the upstream commit the tag names.

The installed `blaze --version` reports the upstream version, as upstream's own
builds of it do.

## What a release holds

An archive holding one directory in upstream's layout: `blaze` under its
versioned name with a `blaze` link to it, the helper programs `blaze` runs, the
`toolchain` shelf, which holds the manifest of the toolchain `blaze` pins and
the sources of its standard libraries, and upstream's README and licences.
Beside it are `install.py`, `release.json` and `SHA256SUMS`. The release notes
list the archive with its size, and state what the programs need from the
machine, as read off the programs themselves.

## Installing

`install.py` reads the release's own description of itself, so it needs no
argument, and nothing but a Python 3 standard library.

```bash
curl -fsSLO https://github.com/KSXGitHub/indexable-blaze-prebuilt-x86-64/releases/latest/download/install.py
```

```bash
python3 install.py
```

```bash
export PATH="$HOME/.blaze/bin:$PATH"
```

It installs into `$BLAZE_HOME`, or `~/.blaze` when that is unset, which is where
upstream's installer installs, and in the same layout. A `blaze` either one
installed is replaced by the next install of the other. `--list` shows what the
release holds, `--release <tag>` pins a release other than the latest,
`--home <dir>` installs somewhere of your choosing, and `--dry-run` says what
would be installed.

`blaze` refuses a home that anyone but you can write to, so `install.py` creates
one with mode 0700 and refuses an existing one that its group or anyone else
can write to.

The `blaze` of 0.20261208.0 reads its toolchain shelf from `~/.blaze/toolchain`
whatever `BLAZE_HOME` says, so a home other than `~/.blaze` leaves it without
the shelf the install put there. Set `HOME` to the directory above such a home
when running `blaze` from it.

Upstream's installer takes the archive as well, through `BLAZE_ARCHIVE`:

```bash
curl -fsSLO https://github.com/KSXGitHub/indexable-blaze-prebuilt-x86-64/releases/download/<tag>/blaze-<tag>-x86_64-unknown-linux-gnu.tar.xz
```

```bash
curl -fsSL https://ix.dev/blaze | BLAZE_ARCHIVE=blaze-<tag>-x86_64-unknown-linux-gnu.tar.xz sh
```

Then use `blaze` in a Cargo workspace as
[upstream describes](https://github.com/indexable-inc/blaze#readme):

```bash
blaze run
```

```bash
blaze test
```

### What you need

| prerequisite                          | why                                                           |
| ------------------------------------- | ------------------------------------------------------------- |
| x86-64 Linux with glibc 2.34 or newer | the oldest glibc upstream supports                            |
| a C compiler such as `gcc`            | `blaze` links with it                                         |
| user namespaces or Landlock           | `blaze` confines build scripts, proc macros and tests in them |
| network access                        | for the first build, and for crates.io dependencies           |
| the home's `bin` on `PATH`            | an installer cannot edit your `PATH`                          |

Upstream's [list of what you
need](https://github.com/indexable-inc/blaze/blob/main/docs/install.md#what-you-need)
explains each, including what to do in a container that refuses them.

### Other platforms

Only x86-64 Linux with glibc is built here. For ARM64 Linux, use upstream's own
releases.

## Verifying what you downloaded

Every release carries `SHA256SUMS` over the archive and `install.py`:

```bash
sha256sum --check --ignore-missing SHA256SUMS
```

Every asset also carries a GitHub build attestation, which ties it to the
workflow run and the commit that produced it:

```bash
gh attestation verify <asset> --repo KSXGitHub/indexable-blaze-prebuilt-x86-64
```

## Reproducing a release

This section is for somebody who wants to rebuild a release rather than download
it, and assumes a clone of this repository at the release's tag and an ARM64
Linux machine.

Everything the build consumes is pinned but one thing. The Blaze source is the
commit `upstream-commit` names, and the compiler is upstream's ARM64 archive
whose SHA-256 `bootstrap-sha256` holds. That compiler pins its own toolchain,
and upstream pins the clang its build scripts run with by digest. The x86-64
glibc the programs link against is Ubuntu's `libc6-dev-amd64-cross` package, at
whatever version the machine's Ubuntu release holds. Every timestamp in the
archive is the upstream commit date rather than the time of the build, and the
archive is written with its entries sorted and its ownership dropped.

The build directory is part of the build rather than a matter of taste, because
a compiler can write the paths it was given into what it produces. The build
compiles in a fixed directory under `/var/tmp`, and runs `blaze` with a `HOME`
of its own inside it. `tools/lib/layout.py` holds the default.

```bash
just build
```

Then compare what came out against the checksums the release carries, which
needs the GitHub CLI:

```bash
just compare-release 0.20261208.0-0
```

It gives a verdict per asset: matching, differing, missing from the rebuild, or
produced by the rebuild and absent from the release. The
[reproducibility workflow](.github/workflows/reproducibility.yaml) runs the
same build and the same comparison with the build cache switched off, and is
started by hand rather than on a schedule.

## Building it yourself

This section is for somebody working on this repository.

`just --list` names every task. `just check` runs the checks that need no build.
`just build` fetches the source and upstream's ARM64 archive, cross-compiles the
programs and writes the archive, and runs on ARM64 Linux with the
`libc6-dev-amd64-cross` package installed. `just smoke-test` then installs the
archive into a scratch directory and runs packages through it, which takes an
x86-64 Linux machine. `just bump <version>` pins another upstream release.

[CLAUDE.md](CLAUDE.md) holds the conventions this repository is written to. It
is addressed to the AI agents that work on it rather than to you, but it is the
place those conventions are recorded.

## Licences

The build scripts and everything else original to this repository are under the
[MIT licence](LICENSE.md). The programs are Blaze's, which upstream licenses
under the MIT licence or the Apache License 2.0 at your option, and the archive
carries both licence texts beside the programs.
