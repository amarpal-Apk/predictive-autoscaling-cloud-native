#!/usr/bin/env bash
# shellcheck source=scripts/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
context
require_owner
demo clean-load
demo fixed
printf 'Demo load stopped. FIXED mode selected. Close dashboard forwards with Ctrl+C.\n'
