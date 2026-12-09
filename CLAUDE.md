# Instructions for AI agents

This file is what an AI agent reads before changing anything here, and
`AGENTS.md` points at it so that other harnesses pick it up. It is written as
rules addressed to an agent rather than as a contributing guide for people.

This repository builds [Blaze](https://github.com/indexable-inc/blaze),
indexable's Rust compiler for AI agents, for x86-64 Linux from a pinned upstream
release, and publishes the result as GitHub release assets. There is no
application here: the deliverable is a release, and everything in the tree
exists to produce one or to check that it is correct.

## Where each kind of logic lives

- **`justfile`** is the entry point for every task. A recipe names a script and
  passes it arguments.
- **`scripts/*.bash`** give each task a name that can be run by hand as well as
  through `just`. Each is a wrapper: it sources `scripts/lib/tool.bash` and
  hands its arguments to a command in `tools/`. A script that grows a decision,
  or reaches for `grep`, `sed` or `awk` to take a string apart, is a script
  doing work that belongs in `tools/`.
- **`.githooks/*`** are one line each, and call `tools/githook.py`.
- **`tools/*.py`** are the commands. Each is run and none is imported, so each
  carries `#!/usr/bin/env python3` and mode 755, and each holds only its
  argument parsing and a call into the library.
- **`tools/lib/*.py`** are the library: the parses, the decisions, the
  toolchain invocations and the archive writing. Each is imported and none is
  run, so none carries a shebang or the executable bit. Some of it runs in CI,
  some in a git hook and some from a build script, which is why neither
  directory is named after any one of them.
- **`install.py`** is the consumer's half of `tools/lib/manifest.py`, and is
  uploaded with each release. It reads `release.json` rather than repeating what
  the manifest says. `tools/lib/packaging.py` rewrites one assignment in it on
  the way into `dist/`, so that the uploaded copy installs the release it was
  uploaded with.
- **`tests/*.py`** are the unit tests, which `tools/run_tests.py` discovers
  and runs. Each is imported by the runner rather than executed, so none
  carries a shebang or the executable bit, and each reaches the library as
  `from lib import ...` without anything setting `PYTHONPATH`, because Python
  puts the directory of the script it was given on the path and the runner sits
  in `tools/`. What belongs here is a parse, a decision or a check that can be
  exercised without a build, which is most of `tools/lib` apart from the parts
  that drive `blaze`, upstream's shell scripts and `git`.

Which of the two a Python file is can be told from where it sits rather than
from reading it, and ruff's `EXE` rules reject a shebang without the executable
bit or the bit without a shebang. Everything is type-annotated and checked by
`mypy --strict`. Where a command would otherwise be imported, the work goes
into the library and the command keeps its argument parsing: `tools/package.py`
over `tools/lib/packaging.py` is that shape, and so is `tools/verify_release.py`
over `tools/lib/release_contract.py`. Give the two different names, because a
command and a library of the same name are both importable from a command and
the wrong one wins.

Everything the build decides is in Python, including the toolchain invocations.
That is not for tidiness: while the computation was in Python and the
invocations in shell, the argument lists were printed as strings and split back
apart with `read -r -a`, which a path with a space would have broken. A command
and the list it is given belong on the same side of the boundary.

## stdout is for a program, stderr is for a person

Narration goes to stderr: progress, what was assembled, which download was
reused, why a check failed. A caller redirecting stdout then catches only what
it asked for, and a hook's explanation cannot land in whatever was reading its
output.

stdout carries only what another program consumes, so every call to
`sys.stdout.write` is a place with a reader: a workflow redirecting markdown
into a file, a runner parsing a workflow command, a caller asking for a
listing. A command that runs `blaze`, `git` or one of upstream's scripts sends
their output to stderr as well, since from its caller's side that is narration
too.

`say` from `tools/lib/console.py` is the stderr channel, and `install.py`
defines its own because it ships alone. Ruff's `T20` rules reject `print`, so
the two spellings are `say` and `sys.stdout.write` and there is no third that
picks a channel by accident.

## Taking a string apart

Where a string has to be parsed, the parse is built from the `take_*` functions
in `tools/lib/take.py`. Each is offered a string and either consumes a prefix and hands
back the remainder, or declines; a parse that owns its input finishes by
requiring the remainder to be empty. `tools/lib/github_text.py` and
`tools/lib/elf_needs.py` are written that way.

A regex is right for an anchored, total check. `tools/lib/release.py` uses them
for `pkgver`, `pkgrel`, the pinned commit id and the pinned digest, and they
should stay. A regex is wrong for a scan, because what a scan gets wrong is
boundaries and repetition, which is exactly what a regex hides. The two scanners
in `tools/lib/github_text.py` replaced regexes that reported two of three bare
references and read a correctly escaped mention as a bare one, and neither fault
was visible by reading.

Where the standard library already parses the format, use it rather than writing
a parser. `release.json` goes through `json`.

## The asset table has one definition

`tools/lib/manifest.py` says which built file goes into which asset and where that
asset unpacks. `tools/lib/packaging.py` writes `release.json` from it,
`tools/lib/inventory.py` renders the release body from that, and `install.py`
reads it back. Adding a file to the release means editing the manifest and
nothing else.

The body is markdown that GitHub renders the way it renders a comment, so a
newline inside a paragraph reaches the page as a `<br>`. Prose there is built
with `paragraph`, which joins the fragments it is wrapped into, and a bare
string in `render` is a line that has to stand on its own.

So do not write the asset list into `README.md`, into a workflow, or into
`install.py`. A second copy is a second thing to forget.

## The build runs on ARM64 and the programs run on x86-64

Upstream publishes `blaze` for ARM64 Linux only, and builds every other target
by cross-compiling with the ARM64 `blaze` it has just built. This repository
does the same with upstream's published ARM64 archive of the pinned version,
which is that binary. `bootstrap-sha256` pins the archive, and upstream's own
installer, `site/install.sh` in the checkout, installs it into a Blaze home in
the build root.

So `just build` runs on ARM64 Linux, and nothing it writes can run there.
`tools/build_blaze.py` checks each program the way upstream's release build
checks its own, because that is the last check before the programs leave the
machine. `just smoke-test` runs on x86-64 Linux, and the `Test` and
`Deployment` workflows hand `dist/` from the one runner to the other, so nothing
is published until the programs have run on x86-64.

`blaze` refuses a home that anyone but its owner can write to. The build and
`install.py` both create the home with mode 0700 for that reason, since a umask
of 002 otherwise leaves it group-writable.

`blaze` reads its toolchain shelf, and the clang `warm-toolchain` checks, from
`.blaze` beneath `HOME` whatever `BLAZE_HOME` says, and the rest of its home,
the store among it, from `BLAZE_HOME`. Upstream's own CI sets `BLAZE_HOME` to
`$HOME/.blaze`, so it never sees the two apart. The build and the smoke test
therefore give `blaze` a `HOME` of their own with `BLAZE_HOME` at `.blaze`
beneath it, and `tools/lib/manifest.py` names that directory once.

## The archive is in upstream's layout

The archive holds one directory laid out as upstream's own archives are, so
upstream's installer takes it through `BLAZE_ARCHIVE` as well as `install.py`
does, and the smoke test runs both. `install.py` writes the Blaze home the way
upstream's installer does.

The `toolchain` shelf is copied from the bootstrap archive rather than built.
Upstream cuts one shelf and copies it into the archive of every target, and
`tools/build_blaze.py` refuses a shelf that does not hold the manifest
`crates/blaze-toolchain/PINNED` names.

## Reproducibility depends on where the build runs

A compiler can write the paths it was given into what it produces, so the
directories the build uses are inputs to it. `tools/lib/layout.py` defaults
`build_root` to `/var/tmp/indexable-blaze-prebuilt-x86-64`, and the source
checkout and the `HOME` the build runs `blaze` with both sit under it, so that
every directory the build hands `blaze` is the same on every machine.

Every input is pinned except one. The source is the commit `upstream-commit`
names, and the compiler is the archive `bootstrap-sha256` names. That compiler
pins its own toolchain through the shelf's manifest, and upstream's
`ensure-clang.sh` checks the clang it downloads against the digest in upstream's
`pins/clang.json`. The x86-64 glibc the programs link against is the
`libc6-dev-amd64-cross` package of whichever Ubuntu release the runner has,
which upstream's release build uses as well.

Changing any of these changes the published checksums, so a change to one is a
change to the release rather than to the build script.

The `Test` and `Deployment` workflows carry what `blaze` computes into its home
from one run to the next in GitHub's cache, under a key that names `pkgver`, so
a tag pushed after a green `Test` run on `master` builds from that run's store.
`tools/lib/layout.py` lists the directories, which are the ones upstream's own
CI caches. The `Reproducibility` workflow switches the cache off, so it is the
check that a store carried between runs builds what a build from nothing builds.

## Cutting a release

1. Run `just bump <version>` to pin an upstream release, such as
   `just bump 0.20261208.0`. It writes the version into `pkgver`, the commit
   upstream's tag `v<version>` names into `upstream-commit`, and the digest the
   release's `SHA256SUMS` lists for the ARM64 archive into `bootstrap-sha256`,
   and resets `pkgrel` to `0` when `pkgver` changed. Edit `pkgrel` by hand
   instead when the same version is rebuilt with a packaging change.
2. Commit with the release identifier as the whole message, which `just version`
   prints. The `commit-msg` hook rejects anything else for such a commit.
3. Tag the commit with the same identifier and push both. `just tag` reads the
   identifier out of the two files rather than having it typed again.

Three things run `tools/lib/release_contract.py`, and each catches a tag the
one before it cannot. The `reference-transaction` hook refuses a tag that
disagrees with the commit it names as the tag is written, which is what makes
`git tag 0.20261208.0-9` on a commit saying otherwise fail rather than
succeed locally. The `pre-push` hook catches a tag written before the hooks were
installed. The first job of the deployment workflow catches one pushed from a
checkout that has neither.

git has no hook for writing a tag, so the `reference-transaction` hook is the
one that can refuse one, and git runs it for every ref update in the repository
rather than for tags alone. Two consequences. It reads the refs and looks for
`refs/tags/` before starting anything, because the processes behind it cost
about 200ms and a commit would otherwise pay that to learn it touched no tag.
And a transaction covers the refs a fetch writes, which git does not let the
hook tell apart from the ones a `git tag` writes, so a tag arriving from a
remote is held to the same contract and one that fails it fails the whole
fetch. The report names the way to take it anyway.

Install the hooks on a fresh checkout with `just install-git-hooks`.

## Validating a change

`just check` runs the checks that need no build: `mypy`, `ruff`, `shellcheck`
and the unit tests. Run it before every commit.

A test that guards an invariant is only real if it fails when the invariant is
broken, so break it once and watch it fail before committing the test. The
invariant worth a test is the one no other check would notice: a scanner's
boundaries, an error path no input reaches in practice, or a contract between
two files that no import ties together.

`just build` runs the whole pipeline on an ARM64 Linux machine.
`just check-packaging` runs on its output there, and
`just smoke-test` runs on it on an x86-64 Linux machine. The `Test` workflow
runs all of it on a pull request, on `master` and on demand. Its `paths-ignore`
skips a prose-only commit pushed to `master`, and a pull request whose whole
diff is prose, but not a prose commit pushed to a pull request that also changes
code: there the filter reads the whole diff. Such a push builds off the cache.

A bash script that is being executed must not be edited. Bash reads a script
incrementally and seeks back to a byte offset between commands, so rewriting the
file under a running build makes it resume in the middle of a line. Python reads
a module once at import, so a module in `tools/` is safe to edit while it runs,
and the wrappers in `scripts/` are short enough to be read in one go.

## Writing

These conventions apply to every doc comment, script comment, commit message
and markdown file here. They are written down because an agent left to itself
produces prose that is long, obvious and unverifiable.

### Do not write documentation that restates the code

Prose that duplicates a fact the code already states is unverified by
construction: nothing fails when the code changes and the prose does not. Before
writing such a sentence, ask what would make it go stale, and prefer the form
that cannot.

- **A count over a list that can grow is a second copy of it.** "The archive
  holds three programs" goes stale the moment upstream adds a fourth. Write
  "The archive holds the programs the manifest lists".
- **Prefer a greppable predicate to a hand-maintained list.** "Every module
  that imports `tools/lib/take.py`" stays true; a list of module names does not.
- **State a fact in exactly one place.** Paths, defaults and asset names have one
  home; everything else points at it.
- **If a passage exists only to restate the code beneath it, delete it.** Length
  is not thoroughness.

### Say what it does, not what it resembles

A metaphor borrowed from outside software states nothing the reader can check.
"The home's mode is load-bearing" claims that changing it breaks something
without saying what. Name the mechanism instead: "`blaze` refuses a home that
its group can write to, so a home created under a umask of 002 stops every
command".

The shapes to avoid are a metaphor from another field ("papers over", "baked
in"), an unnamed standard ("earns its keep", "worth the complexity"),
anthropomorphism ("blaze wants a private home"), and a vogue phrase ("low-hanging
fruit", "moves the needle"). Software's own vocabulary is not the fault: pass,
walk, hook, cache, prefix and driver are terms, not figures.

Do not use an em dash to join two clauses. It hides loose phrasing that a
rewrite would expose. Restructure the sentence so each clause stands on its own
rather than swapping the dash for another mark.

Write prose in ASCII. A Unicode ellipsis is the one that keeps appearing; where
the character itself is the subject, name it rather than print it, as the
subject-length check does in describing what GitHub appends. The `✖` and `•` in
the hooks' own output are deliberate terminal decoration and stay.

### Repeat the word; do not vary it

A synonym signals a distinction, so where there is none it sends the reader
looking for one. The same thing is called the same thing every time it comes up.
Spell a value the way the code spells it: the manifest says `shelf`, so the
prose says shelf rather than toolchain cache, store or bundle.

### Every passage must read on its own

A sentence that takes its meaning from a neighbouring one breaks when anything
is inserted between them, and nothing fails when it does. The reader arrives
from a `grep` hit or a diff hunk, not in writing order.

- **A positional reference** such as "the script above" points at the wrong thing
  once an item moves. Name it instead.
- **A dangling comparative** such as a bare "likewise" or "the same", whose
  antecedent is in another passage, costs less to restate than to chase.

A back-reference inside the same passage is not the fault, and neither is prose
introducing what immediately follows.

### Shipped docs address the consumer, not the contributor

`README.md` and the release notes are read by somebody who has downloaded a
release and never cloned this repository. They may name only what that reader
can reach: an asset, a tool, a command, an upstream project.

A heading may switch audience where the reader has to clone to go further, which
is what `README.md` does for building and for reproducing a release. Outside
such a section, a justfile recipe, a script in `scripts/` and a file in `tools/`
are all things the reader does not have.

Everything else is contributor-only and may say whatever is useful: this guide,
the comments in the scripts, and the docstrings in `tools/`.

### Re-read new prose before committing

Prose that breaks these conventions still passes `just check`. You are the only
check it has, and writing a passage is a separate pass from checking one. Before
committing, re-read every comment, docstring and markdown paragraph the diff
touches against the conventions that govern it.

## Commit messages

Every commit follows
[Conventional Commits](https://www.conventionalcommits.org/): a
`type(scope): subject` header with the type drawn from the usual set (`feat`,
`fix`, `docs`, `chore`, `ci`, `refactor`, `style`, `build`, `test`, `perf`), an
optional scope in parentheses, and a `!` after the type or scope for a breaking
change.

The single exception is a release commit, whose message is the release
identifier alone.

The subject is one line of at most 72 characters. GitHub truncates a longer one
in its web UI and folds the overflow into the body, so the commit reads as a
mangled title and body. Move anything that does not fit into the body, after a
blank line. `INDEXABLE_BLAZE_PREBUILT_ALLOW_LONG_SUBJECT=true` skips the length
check for one commit when a longer subject is genuinely warranted.

### Issue and pull-request references

Never write a bare `#NNN`. A reference is bare when a `#` followed by digits is
not immediately preceded by an ASCII word character, which is the form GitHub
autolinks against this repository. Write
`KSXGitHub/indexable-blaze-prebuilt-x86-64#123` for this repository,
`owner/repo#123` for another, or the absolute URL. To enumerate list
items, number them without `#`, since "`#1`" otherwise autolinks as issue 1.

### `@handle` mentions

Never write a bare `@handle`. Outside backticks GitHub autolinks it as a user or
team mention, which pings that account again on every commit, comment and
rebase that carries the message. Wrap it in backticks. A genuinely intended
mention belongs in the pull request or issue body.

The `commit-msg` hook rejects both shapes.

## Symlinks

This file is the authoritative copy. It is also exposed under another name so
that other agent harnesses pick it up:

- `AGENTS.md`, a symlink to `CLAUDE.md`.

Edit `CLAUDE.md` only; the symlink follows.
