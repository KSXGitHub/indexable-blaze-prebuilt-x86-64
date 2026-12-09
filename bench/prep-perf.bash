#!/bin/bash
# prep-perf.bash <perfectionist checkout> <message file>: stages a version bump that satisfies the
# version-bump contract, and writes the matching commit message, so deploy-check's commit-msg path
# reads the staged diff, checks it, and succeeds.
set -euo pipefail
root=$1 msg=$2
cd "$root"
old=$(sed -n 's/^version = "\(.*\)"$/\1/p' Cargo.toml | head -1)
new=0.0.0-rc.999
sed -i "0,/^version = \"$old\"/s//version = \"$new\"/" Cargo.toml
python3 - "$old" "$new" <<'PY'
import sys
old, new = sys.argv[1:]
lines = open("Cargo.lock").read().split("\n")
for index, line in enumerate(lines):
    if line == 'name = "perfectionist"':
        assert lines[index + 1] == f'version = "{old}"', lines[index + 1]
        lines[index + 1] = f'version = "{new}"'
open("Cargo.lock", "w").write("\n".join(lines))
PY
git add Cargo.toml Cargo.lock
git diff --cached --stat
printf '%s\n' "$new" > "$msg"
