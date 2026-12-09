#!/bin/bash
# Times each program under each runner: a first run with that runner's cache emptied, REPEAT cached runs,
# and one run after an edit to the program's main function. Checks every run's output against the
# native release build's.
#
# Environment:
#   BENCH    this directory (progs/, py/, data/)
#   PERF     a perfectionist checkout with a version bump staged (prep-perf.bash)
#   MSG      the commit message file deploy-check reads
#   OUT      where results.tsv and the logs go
#   MACHINE  a label for the machine
#   RUNNERS  which runners, from: native python runrs relax cargo blaze
#   PROGRAMS which programs (default: all)
#   RELAX    the relax binary
#   BLAZE_PRISTINE  a copy of BLAZE_HOME, without bin/ and toolchain/, restored before a first run
#   REPEAT   cached runs per program (default 5)
#   RUN_TIMEOUT  seconds before one run is stopped (default 1800)
set -u
: "${BENCH:?}" "${PERF:?}" "${MSG:?}" "${OUT:?}" "${MACHINE:?}" "${RUNNERS:?}"
REPEAT=${REPEAT:-5}
PROGRAMS=${PROGRAMS:-"hello sieve wordfreq gitinfo refs jsonsum tomljson deploy-check"}
TOMLDOC=$'name = "demo"\nversion = "1.2.3"'
mkdir -p "$OUT/logs" "$OUT/native"
RESULTS=$OUT/results.tsv
[ -f "$RESULTS" ] || printf 'machine\trunner\tprogram\tscenario\trun\tseconds\texit\tmaxrss_kb\toutput\n' > "$RESULTS"

args_of() {
  case $1 in
    hello) ARGS=(a b) ;;
    sieve) ARGS=(2000000) ;;
    wordfreq) ARGS=("$PERF/src") ;;
    gitinfo|refs) ARGS=("$PERF") ;;
    jsonsum) ARGS=("$BENCH/data/items.json") ;;
    tomljson) ARGS=("$TOMLDOC") ;;
    deploy-check) ARGS=("$PERF" commit-msg "$MSG") ;;
  esac
}
dir_of() { if [ "$1" = deploy-check ]; then echo "$PERF"; else echo "$BENCH/progs/$1"; fi; }
main_of() { if [ "$1" = deploy-check ]; then echo "$PERF/tools/deploy-check/src/main.rs"; else echo "$BENCH/progs/$1/src/main.rs"; fi; }

# A real change to the main function: a string literal changes, so no cache can reuse the old body.
edit_main() {
  local file; file=$(main_of "$1")
  cp "$file" "$file.orig"
  if [ "$1" = deploy-check ]; then
    sed -i 's/eprintln!("deploy-check: {error}")/eprintln!("deploy-check! {error}")/' "$file"
  else
    sed -i '0,/println!("/s//println!("EDITED /' "$file"
  fi
  cmp -s "$file" "$file.orig" && { echo "edit_main: nothing changed in $file" >&2; exit 1; }
}
revert_main() { local file; file=$(main_of "$1"); mv "$file.orig" "$file"; }

command_of() { # sets CMD for runner $1, program $2
  local runner=$1 prog=$2 dir; dir=$(dir_of "$prog")
  case $runner in
    native) CMD=("$OUT/native/$prog") ;;
    python) CMD=(python3 "$BENCH/py/$prog.py") ;;
    runrs) CMD=(rust "$(main_of "$prog")") ;;
    relax)
      if [ "$prog" = deploy-check ]; then CMD=("$RELAX" run --unattended --quiet _deploy_check --)
      else CMD=("$RELAX" run --unattended --quiet "$prog" --); fi ;;
    cargo)
      # deploy-check: the command perfectionist's commit-msg hook runs.
      if [ "$prog" = deploy-check ]; then
        CMD=(cargo --config 'target."cfg(all())".linker="cc"' run --locked --package _deploy_check --bin deploy-check --)
      else CMD=(cargo run --locked --quiet --); fi ;;
    blaze)
      if [ "$prog" = deploy-check ]; then CMD=(blaze run --quiet --stats --allow-all -p _deploy_check --bin deploy-check --)
      else CMD=(blaze run --quiet --stats --allow-all --); fi ;;
  esac
}

empty_cache() { # the runner's cache for this program
  local runner=$1 dir; dir=$(dir_of "$2")
  case $runner in
    relax) rm -rf "$dir/target/relax" ;;
    cargo) rm -rf "$dir/target/debug" ;;
    blaze)
      rm -rf "$dir/.blaze"
      find "$BLAZE_HOME" -mindepth 1 -maxdepth 1 ! -name bin ! -name toolchain -exec rm -rf {} +
      cp -a "$BLAZE_PRISTINE/." "$BLAZE_HOME/" ;;
  esac
}

# Expected output: the native release build's stdout and exit code.
expected() {
  local prog=$1
  if [ ! -f "$OUT/native/$prog.expected" ]; then
    args_of "$prog"
    (cd "$(dir_of "$prog")" && "$OUT/native/$prog" "${ARGS[@]}" > "$OUT/native/$prog.expected" 2> /dev/null; echo "exit $?" >> "$OUT/native/$prog.expected")
  fi
}

time_one() { # runner program scenario run
  local runner=$1 prog=$2 scenario=$3 run=$4 dir label start end code verdict
  dir=$(dir_of "$prog"); args_of "$prog"; command_of "$runner" "$prog"
  label=$runner-$prog-$scenario-$run
  cd "$dir"
  start=$(date +%s.%N)
  timeout -k 30 "${RUN_TIMEOUT:-1800}" /usr/bin/time -f '%M' -o "$OUT/logs/$label.rss" "${CMD[@]}" "${ARGS[@]}" > "$OUT/logs/$label.out" 2> "$OUT/logs/$label.err" < /dev/null
  code=$?
  end=$(date +%s.%N)
  { sed 's/^EDITED //' "$OUT/logs/$label.out"; echo "exit $code"; } > "$OUT/logs/$label.cmp"
  if cmp -s "$OUT/logs/$label.cmp" "$OUT/native/$prog.expected"; then verdict=same; else verdict=different; fi
  printf '%s\t%s\t%s\t%s\t%s\t%.3f\t%s\t%s\t%s\n' "$MACHINE" "$runner" "$prog" "$scenario" "$run" \
    "$(echo "$end - $start" | bc)" "$code" "$(tail -1 "$OUT/logs/$label.rss")" "$verdict" | tee -a "$RESULTS"
  LAST_CODE=$code
}

for prog in $PROGRAMS; do
  expected "$prog"
  for runner in $RUNNERS; do
    [ "$runner" = python ] && [ ! -f "$BENCH/py/$prog.py" ] && continue
    case $runner in
      native|python|runrs)
        # No cache to empty: every run reads and runs the source (or the binary) afresh.
        for run in $(seq 1 "$REPEAT"); do time_one "$runner" "$prog" run "$run"; done ;;
      *)
        empty_cache "$runner" "$prog"
        time_one "$runner" "$prog" first 1
        # A first run stopped by the timeout leaves nothing cached, so the later runs would only repeat it.
        if [ "$LAST_CODE" = 124 ]; then continue; fi
        for run in $(seq 1 "$REPEAT"); do time_one "$runner" "$prog" cached "$run"; done
        edit_main "$prog"
        time_one "$runner" "$prog" edited 1
        revert_main "$prog" ;;
    esac
  done
done
