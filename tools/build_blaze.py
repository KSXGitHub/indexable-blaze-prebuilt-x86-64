#!/usr/bin/env python3
"""Cross-compile Blaze for x86-64 with upstream's ARM64 `blaze`, and assemble the archive's content.

Everything that decides the bytes is pinned: the source is one upstream commit,
the compiler is upstream's own ARM64 archive of the same version, and that
compiler pins its toolchain and clang itself. The build runs in a fixed
directory, so repeating it produces the same bytes.

Each program is checked as upstream's release build checks it before the
archive is assembled: an x86-64 ELF64 file that names no glibc newer than 2.34
and imports none of the C23 variants glibc 2.38 added.
"""

from __future__ import annotations

import shutil
import sys

from lib import blaze_build, bootstrap, elf_needs, layout, manifest
from lib.console import say
from lib.gitcmd import GitError
from lib.host import HostError, require_host
from lib.release import ReleaseError
from lib.run import CommandError, run


def check_inputs(plan: layout.Layout) -> None:
    require_host(manifest.BOOTSTRAP_TARGET)
    if not (plan.source / ".git").is_dir():
        raise CommandError(f"no checkout at {plan.source}; fetch the source first")
    if not bootstrap.compiler(plan).exists() or not plan.bootstrap.is_dir():
        raise CommandError(f"no bootstrap in {plan.blaze_home}; fetch the bootstrap first")
    if not (blaze_build.SYSROOT / blaze_build.SYSROOT_MARKER).is_file():
        raise CommandError(
            f"no x86-64 glibc headers in {blaze_build.SYSROOT}; install the {blaze_build.SYSROOT_PACKAGE} package"
        )


def compile_programs(plan: layout.Layout) -> None:
    source = plan.source
    compiler = bootstrap.compiler(plan)
    environment = blaze_build.environment(plan)
    (source / blaze_build.RELEASE_FILE).write_text(f"{plan.release.pkgver}\n", encoding="utf-8")

    run(["bash", source / blaze_build.CLANG_INSTALLER], cwd=source, extra_env=environment)
    for target in (manifest.BOOTSTRAP_TARGET, manifest.TARGET):
        run([compiler, "warm-toolchain", "--target", target, "--stats"], cwd=source, extra_env=environment)

    out = plan.blaze_stage
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for program in manifest.PROGRAMS:
        built = out / program.binary
        run(blaze_build.build_command(compiler, program, built), cwd=source, extra_env=environment)
        built.chmod(0o755)
        found = blaze_build.problems(elf_needs.needs_of(built))
        if found:
            raise CommandError(f"{program.binary} cannot ship: {'; '.join(found)}")
        say(f"build-blaze: {program.binary} passes the checks for x86-64 and glibc {blaze_build.GLIBC_CEILING}")


def assemble(plan: layout.Layout) -> None:
    out = plan.blaze_stage
    shelf = out / manifest.SHELF_DIRECTORY
    shutil.copytree(plan.bootstrap / manifest.SHELF_DIRECTORY, shelf)
    pinned_file = plan.source / blaze_build.PINNED_FILE
    pinned = blaze_build.pinned_manifest(pinned_file.read_text(encoding="utf-8"))
    if pinned is None:
        raise CommandError(f"{pinned_file} does not hold a SHA-256 digest")
    if not (shelf / pinned).is_file():
        raise CommandError(f"the shelf in {plan.bootstrap} has no {pinned}, the manifest {pinned_file} names")
    for name in manifest.DOCUMENTS:
        shutil.copyfile(plan.source / name, out / name)
    say(f"build-blaze: assembled {out} from {plan.pins.upstream_commit}")


def main() -> int:
    plan = layout.read()
    check_inputs(plan)
    compile_programs(plan)
    assemble(plan)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (CommandError, GitError, HostError, ReleaseError, elf_needs.ElfError) as error:
        say(f"build-blaze: {error}")
        sys.exit(1)
