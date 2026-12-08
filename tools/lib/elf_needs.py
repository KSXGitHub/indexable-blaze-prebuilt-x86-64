"""What a built executable is and asks of the machine that runs it, read off `readelf`.

The release body states these, so that a consumer can tell before downloading
whether the binary starts on their machine, and the build refuses a binary
whose answers are wrong for the release. They are read off the binary on every
build rather than written down, because they move whenever upstream calls a
newer libc function or links another library.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .run import output
from .take import take_literal, take_until

NEEDED_MARKER = "(NEEDED)"
LIBRARY_FIELD = "Shared library: ["
VERSION_NEEDS_HEADER = "Version needs section"
SECTION_HEADER = "Version "
GLIBC_PREFIX = "GLIBC_"
NO_VERSIONS = "No version information found in this file."
"""What `readelf --version-info` prints for a binary with no symbol versions,
which is every binary `blaze` links."""
WEAK_FLAG = "WEAK"
HEADER_INDENT = "  "
CLASS_FIELD = "Class:"
MACHINE_FIELD = "Machine:"
UNDEFINED_INDEX = "UND"
GLOBAL_BINDING = "GLOBAL"
SYMBOL_FIELDS = 8
"""`Num: Value Size Type Bind Vis Ndx Name`, the columns of a `--dyn-syms` row
that names a symbol."""


class ElfError(Exception):
    """`readelf` output that does not read the way this module expects."""


@dataclass(frozen=True)
class Needs:
    elf_class: str
    """What the header says the file is, such as `ELF64`."""

    machine: str
    """The instruction set the header names, such as `Advanced Micro Devices X86-64`."""

    glibc: str | None
    """The newest glibc symbol version the binary cannot start without, or None
    for a binary that carries no symbol versions and so names none."""

    libraries: tuple[str, ...]
    """The shared libraries the binary names, in the order it names them."""

    undefined: tuple[str, ...]
    """The global symbols the binary imports, as `readelf --syms` spells them."""


def header_field(header: str, field: str) -> str:
    """The value of one field of what `readelf --file-header` prints.

    Each field sits on a line of its own, indented, as `  Machine:  AArch64`.
    """
    for line in header.splitlines():
        indented = take_literal(line, HEADER_INDENT)
        named = take_literal(indented[1], field) if indented is not None else None
        if named is not None:
            value = named[1].strip()
            if not value:
                raise ElfError(f"the header's {field} field is empty")
            return value
    raise ElfError(f"the header has no {field} field")


def undefined_globals(symbols: str) -> list[str]:
    """The global symbols `readelf --use-dynamic --syms` lists as undefined, which the binary imports.

    Each such row reads `   1: 0000000000000000  0 FUNC  GLOBAL DEFAULT  UND getenv@GLIBC_2.2.5 (3)`.
    """
    found: list[str] = []
    for line in symbols.splitlines():
        fields = line.split()
        if len(fields) < SYMBOL_FIELDS or not fields[0].endswith(":") or not fields[0][:-1].isdigit():
            continue
        if fields[4] == GLOBAL_BINDING and fields[6] == UNDEFINED_INDEX:
            found.append(fields[7])
    return found


def needed_libraries(dynamic: str) -> list[str]:
    """The libraries `readelf --dynamic` lists as `NEEDED`.

    Each such line reads `0x... (NEEDED)  Shared library: [libssl.so.3]`.
    """
    found: list[str] = []
    for line in dynamic.splitlines():
        before = take_until(line, NEEDED_MARKER)
        if before is None:
            continue
        rest = before[1][len(NEEDED_MARKER) :].lstrip()
        field = take_literal(rest, LIBRARY_FIELD)
        name = take_until(field[1], "]") if field is not None else None
        if name is None or name[1] != "]" or not name[0]:
            raise ElfError(f"a NEEDED entry does not name one library: {line.strip()!r}")
        found.append(name[0])
    return found


def version_numbers(version: str) -> tuple[int, ...]:
    """`2.34` as `(2, 34)`, so that versions compare as numbers rather than as text."""
    numbers = version.split(".")
    if not all(number.isdigit() for number in numbers):
        raise ElfError(f"{version!r} is not a numbered version")
    return tuple(int(number) for number in numbers)


def _version(name: str) -> tuple[int, ...]:
    try:
        return version_numbers(name[len(GLIBC_PREFIX) :])
    except ElfError as error:
        raise ElfError(f"the binary needs {name}, which is not a numbered glibc version") from error


def required_glibc(versions: str) -> str | None:
    """The newest glibc version `readelf --version-info` says the binary requires,
    or None when `readelf` finds no symbol versions in it at all.

    A requirement marked `WEAK` is not one: every symbol bound to it is a weak
    reference, which the program looks up at run time and does without when the
    libc lacks it, so the dynamic loader starts the binary on an older glibc
    all the same. Each entry of the needs section reads
    `0x0230:   Name: GLIBC_2.34  Flags: none  Version: 2`.
    """
    if any(line.strip() == NO_VERSIONS for line in versions.splitlines()):
        return None
    inside = False
    required: list[str] = []
    for line in versions.splitlines():
        if line.startswith(SECTION_HEADER):
            inside = line.startswith(VERSION_NEEDS_HEADER)
            continue
        words = line.split()
        if not inside or "Name:" not in words or "Flags:" not in words:
            continue
        name = words[words.index("Name:") + 1]
        flags = words[words.index("Flags:") + 1 : words.index("Version:") if "Version:" in words else None]
        if name.startswith(GLIBC_PREFIX) and WEAK_FLAG not in flags:
            required.append(name)
    if not required:
        raise ElfError("the binary requires no glibc version, which no dynamically linked binary does")
    return max(required, key=_version)[len(GLIBC_PREFIX) :]


def parse_needs(name: str, header: str, dynamic: str, symbols: str, versions: str) -> Needs:
    """What the four `readelf` listings of the binary `name` say it needs.

    A binary that loads a library and lists no symbol it imports is refused,
    because that is what `readelf --dyn-syms` prints for a binary `blaze` links:
    it reads the symbols through the section headers, which such a binary does
    not have. `needs_of` reads them through the dynamic segment instead.
    """
    libraries = tuple(needed_libraries(dynamic))
    undefined = tuple(undefined_globals(symbols))
    if libraries and not undefined:
        raise ElfError(f"readelf lists no symbol that {name} imports, though it loads {', '.join(libraries)}")
    return Needs(
        elf_class=header_field(header, CLASS_FIELD),
        machine=header_field(header, MACHINE_FIELD),
        glibc=required_glibc(versions),
        libraries=libraries,
        undefined=undefined,
    )


def needs_of(binary: Path) -> Needs:
    """What `readelf` says `binary` needs."""
    return parse_needs(
        binary.name,
        header=output(["readelf", "--wide", "--file-header", binary]),
        dynamic=output(["readelf", "--wide", "--dynamic", binary]),
        symbols=output(["readelf", "--wide", "--use-dynamic", "--syms", binary]),
        versions=output(["readelf", "--wide", "--version-info", binary]),
    )
