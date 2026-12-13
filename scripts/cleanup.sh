#!/usr/bin/env bash
# shellcheck source=scripts/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
[[ $# == 1 && $1 == "${DEMO_CONTEXT:-}:$ns" ]] ||
  die 'Confirm explicitly with scripts/cleanup.sh "$DEMO_CONTEXT:predictive-autoscaling".'
context
require_owner
if [[ -n $(k get deployment order-service --ignore-not-found -o name) ]]; then
  demo cleanup
else
  # Let cleanup resume after a partial deployment or removal.
  k delete job,configmap demo-stability --ignore-not-found
  kubectl delete -f "$root/optional/grafana.yaml" --ignore-not-found
  kubectl delete -f "$root/base" --ignore-not-found
  k delete svc,configmap order-service --ignore-not-found
fi
printf 'Demo resources removed. Namespace, PostgreSQL, secrets and persistent data retained.\n'
