#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# Write the build tree into an archive again and check it comes out identical.
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/lib/tool.bash"

tool check_packaging "$@"
