#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# On an x86-64 machine, install dist/ into a scratch directory and run packages through it.
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/lib/tool.bash"

tool smoke_test "$@"
