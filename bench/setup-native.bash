#!/bin/bash
# Builds every program in release mode into $OUT/native, outside the programs' own target
# directories so that emptying a runner's cache leaves these alone. Also fetches every crate,
# so no timed run downloads one.
set -euo pipefail
: "${BENCH:?}" "${PERF:?}" "${OUT:?}"
mkdir -p "$OUT/native"
export CARGO_TARGET_DIR=$OUT/native-target
for dir in "$BENCH"/progs/*/; do
  name=$(basename "$dir")
  (cd "$dir" && { [ -f Cargo.lock ] || cargo generate-lockfile; } && cargo fetch --locked && cargo build --release --locked --quiet)
  cp "$CARGO_TARGET_DIR/release/$name" "$OUT/native/$name"
done
(cd "$PERF" && cargo fetch --locked && cargo --config 'target."cfg(all())".linker="cc"' build --release --locked --quiet -p _deploy_check --bin deploy-check)
cp "$CARGO_TARGET_DIR/release/deploy-check" "$OUT/native/deploy-check"
