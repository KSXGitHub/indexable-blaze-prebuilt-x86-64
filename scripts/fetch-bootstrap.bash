#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# Download, check and install upstream's ARM64 blaze, which compiles this release.
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/lib/tool.bash"

tool fetch_bootstrap "$@"
