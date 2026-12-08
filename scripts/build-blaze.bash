#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# Cross-compile Blaze for x86-64 and assemble it with its shelf into build/blaze.
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/lib/tool.bash"

tool build_blaze "$@"
