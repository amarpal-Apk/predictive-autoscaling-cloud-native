#!/usr/bin/env bash
# shellcheck source=scripts/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
host_checks
context
metrics_ready
printf 'Setup checks passed. Use the image handoff to import verified images, then run scripts/start.sh.\n'
