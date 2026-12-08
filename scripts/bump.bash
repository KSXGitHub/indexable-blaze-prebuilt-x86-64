#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# Pin another upstream release, and what upstream published under it.
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/lib/tool.bash"

tool bump "$@"
