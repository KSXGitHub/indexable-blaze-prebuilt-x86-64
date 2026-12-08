#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# Write the build tree into the release archive under dist/.
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/lib/tool.bash"

tool package "$@"
