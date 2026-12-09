#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# Print the directories the build cache carries from one run to the next.
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/lib/tool.bash"

tool cache_paths "$@"
