#!/usr/bin/env bash
set -euo pipefail
root=infrastructure/kubernetes/lightweight
ns=predictive-autoscaling
export DEMO_CONTEXT=kind-lightweight DEMO_RUNTIME=kind
export DEMO_IMAGE_RECEIPT="$RUNNER_TEMP/images/lightweight-images.ids"
out=$(mktemp -d "$RUNNER_TEMP/lightweight-results/stability-XXXXXX")
printf '%s\n' "$out" > "$RUNNER_TEMP/lightweight-results-dir"

finish() {
  local rc=$?
  kubectl -n "$ns" get events --sort-by=.lastTimestamp -o json > "$out/events.json" || rc=1
  kubectl get events -A --field-selector type=Warning -o json > "$out/warnings.json" || rc=1
  if kubectl -n "$ns" get deploy/order-service >/dev/null 2>&1; then
    scripts/stop.sh > "$out/stop.log" 2>&1 || rc=1
    kubectl -n "$ns" get deploy/order-service -o json | jq -e '.spec.replicas == 1 and .status.readyReplicas == 1' || rc=1
    kubectl -n "$ns" get hpa,job -o json | jq -e '.items | length == 0' || rc=1
  fi
  printf '%s\n' "$rc" > "$out/exit-status.txt"
  exit "$rc"
}
trap finish EXIT
kubectl apply -f "$root/kind/metrics-server.yaml"
scripts/setup.sh
scripts/start.sh --grafana
python3 "$root/demo/soak.py" "$out/soak" --minutes 30 2>&1 | tee "$out/soak.log"
python3 "$root/demo/review.py" "$out/soak"
