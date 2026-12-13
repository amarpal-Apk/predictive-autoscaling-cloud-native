#!/usr/bin/env bash
# shellcheck source=scripts/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
case "${1:-}" in
  fixed|reactive|html|grafana|watch|grafana-on) [[ $# == 1 ]] || die 'This operation takes no arguments.' ;;
  qualify|predictive|run) [[ $# == 2 || ( $# == 3 && $1 != predictive ) ]] || die 'Pass a receipt or a fresh evidence directory as documented.' ;;
  *) die 'Usage: scripts/demo.sh fixed|reactive|predictive RECEIPT|qualify DIR [60|70]|run DIR [60|70]|html|grafana|grafana-on|watch' ;;
esac
context
require_owner
case "$1" in
  qualify|run)
    need python3
    need git
    output=$(realpath -m "$2")
    [[ ! -e $output ]] || die 'Choose a new evidence directory.'
    [[ -d $(dirname "$output") ]] || die 'Create the evidence directory parent first.'
    candidate=${3:-70}
    [[ $candidate == 60 || $candidate == 70 ]] || die 'Capacity candidate must be 60 or 70 RPS.'
    [[ -z $(k get job,configmap demo-stability --ignore-not-found -o name) ]] ||
      die 'A previous demo Job exists. Preserve its evidence and use scripts/stop.sh first.'
    if [[ $1 == qualify ]]; then
      soak "$output" --capacity "$candidate" --qualify-only
    else
      # Save the evidence even on failure and restore the single-writer FIXED mode.
      finish() {
        local status=$?
        trap - EXIT
        if [[ -d $output ]]; then
          k get events --sort-by=.lastTimestamp >"$output/events.txt" || status=1
        fi
        demo clean-load || status=1
        demo fixed || status=1
        rm -f "$KUBECONFIG_TEMP"
        exit "$status"
      }
      trap finish EXIT
      trap 'exit 130' INT
      trap 'exit 143' TERM
      soak "$output" --capacity "$candidate" --minutes 5
    fi
    ;;
  *) demo "$@" ;;
esac
