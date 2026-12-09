set shell := ["bash", "-euo", "pipefail", "-c"]

python := env("PYTHON", "python3")
pkgver := trim(shell("cat pkgver"))
pkgrel := trim(shell("cat pkgrel"))

# List the recipes
default:
    @just --list

# Print the release identifier, which is also the tag and the release name
version:
    @echo "{{ pkgver }}-{{ pkgrel }}"

# Tag HEAD with the release identifier, reading it rather than typing it
tag:
    git tag "{{ pkgver }}-{{ pkgrel }}"

# Point git at the hooks in .githooks
install-git-hooks:
    git config core.hooksPath .githooks

# Stop git using the hooks in .githooks
uninstall-git-hooks:
    git config --unset core.hooksPath 2>/dev/null || true

# Check that a tag, the commit it points at, and the release files at it all agree
verify-release ref commit="HEAD":
    {{ python }} tools/verify_release.py '{{ ref }}' '{{ commit }}'

# Pin another upstream release, such as 0.20261208.0, and what it published
bump version:
    ./scripts/bump.bash '{{ version }}'

# Put the pinned Blaze source where the build reads it
source:
    ./scripts/fetch-source.bash

# Download, check and install upstream's ARM64 blaze, which compiles this release
bootstrap:
    ./scripts/fetch-bootstrap.bash

# Cross-compile Blaze for x86-64 and assemble it with its shelf into build/blaze
build-blaze:
    ./scripts/build-blaze.bash

# Print the directories the build cache carries from one run to the next
cache-paths:
    @./scripts/cache-paths.bash

# Write the build tree into the release archive under dist/
package:
    ./scripts/package.bash

# Everything on an ARM64 machine: fetch the inputs, build, and write the archive
build: source bootstrap build-blaze package

# Write the build tree into an archive again and check it comes out identical
check-packaging:
    ./scripts/check-packaging.bash

# On an x86-64 machine, install dist/ into a scratch directory and run packages through it
smoke-test:
    ./scripts/smoke-test.bash

# Compare what dist/ holds against the checksums a published release carries
compare-release tag repository="KSXGitHub/indexable-blaze-prebuilt-x86-64":
    {{ python }} tools/reproduce.py --repository '{{ repository }}' compare --release '{{ tag }}'

# Check the types and the lints of the Python
check-python:
    {{ python }} -m mypy
    {{ python }} -m ruff check
    {{ python }} -m ruff format --check

# Apply what ruff can fix, then reformat
fix-python:
    {{ python }} -m ruff check --fix
    {{ python }} -m ruff format

# Check the shell scripts and the git hooks
check-shell:
    shellcheck -x scripts/*.bash scripts/lib/*.bash .githooks/*

# Run the unit tests, or only those whose name holds the pattern
test pattern="":
    {{ python }} tools/run_tests.py {{ pattern }}

# Every check that does not need a build
check: check-python check-shell test

# Remove the build tree and the archives, leaving the source checkout alone
clean:
    rm -rf build dist
