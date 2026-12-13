#!/usr/bin/env bash
# shellcheck source=scripts/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
[[ $# == 0 || ( $# == 1 && $1 == --grafana ) ]] || die 'Usage: scripts/start.sh [--grafana]'
host_checks
context
metrics_ready
verify_images imported
claim
if [[ -n $(k get deployment order-service --ignore-not-found -o name) ]]; then
  demo fixed
fi
demo deploy
if [[ ${1:-} == --grafana ]]; then demo grafana-on; fi
verify_images running
# Metrics Server and Prometheus may need a few scrapes on first deployment.
for attempt in {1..8}; do
  if demo preflight && prediction_ready; then
    printf 'Predictor health and fresh Prometheus metrics verified.\n'
    exit 0
  fi
  printf 'Waiting for initial metrics (attempt %s of 8).\n' "$attempt"
  sleep 5
done
die 'Application preflight did not pass. Inspect scripts/status.sh and namespace events.'
