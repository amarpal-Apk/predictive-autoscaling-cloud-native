#!/usr/bin/env bash
set -euo pipefail
root=infrastructure/kubernetes/lightweight
ns=predictive-autoscaling
export DEMO_CONTEXT=kind-lightweight DEMO_RUNTIME=kind
export DEMO_IMAGE_RECEIPT="$RUNNER_TEMP/images/lightweight-images.ids"
mkdir -p "$RUNNER_TEMP/lightweight-results"
out=$(mktemp -d "$RUNNER_TEMP/lightweight-results/portable-XXXXXX")
printf '%s\n' "$out" > "$RUNNER_TEMP/lightweight-results-dir"

for script in scripts/*.sh "$root/kind/portable.sh"; do bash -n "$script"; done
shellcheck --severity=warning scripts/*.sh "$root/kind/portable.sh"
bash scripts/test-portable.sh

if DEMO_CONTEXT=invalid scripts/setup.sh >"$out/invalid-context.log" 2>&1; then exit 1; fi
grep -F 'does not match' "$out/invalid-context.log"
if scripts/cleanup.sh >"$out/unconfirmed-cleanup.log" 2>&1; then exit 1; fi
grep -F 'Confirm explicitly' "$out/unconfirmed-cleanup.log"

kubectl apply -f "$root/kind/metrics-server.yaml"
scripts/setup.sh
kubectl create namespace "$ns"
if scripts/start.sh >"$out/unowned-namespace.log" 2>&1; then exit 1; fi
grep -F 'namespace is not owned' "$out/unowned-namespace.log"
# Remove only the empty namespace created by this hosted test.
kubectl delete namespace "$ns"
scripts/start.sh --grafana
kubectl -n "$ns" create secret generic portable-sentinel --from-literal=fixture=keep
kubectl -n "$ns" create configmap portable-sentinel --from-literal=fixture=keep
uid=$(kubectl -n "$ns" get deploy/order-service -o jsonpath='{.metadata.uid}')
scripts/start.sh --grafana
test "$(kubectl -n "$ns" get deploy/order-service -o jsonpath='{.metadata.uid}')" = "$uid"
scripts/status.sh
proxy="/api/v1/namespaces/$ns/services"
kubectl get --raw "$proxy/prediction-service:8090/proxy/health" | jq -e .healthy
kubectl get --raw "$proxy/grafana:3000/proxy/api/health" | jq -e '.database == "ok"'
scripts/demo.sh reactive
kubectl -n "$ns" get hpa order-service
scripts/stop.sh
mkdir "$out/wrong-node"
jq -n '{verified_rps:60,profile:"demo",node_uid:"different-node",order_image_id:"different-image"}' \
  > "$out/wrong-node/capacity.json"
if scripts/demo.sh predictive "$out/wrong-node" > "$out/rejected-receipt.log" 2>&1; then exit 1; fi
grep -F 'Calibration receipt does not match' "$out/rejected-receipt.log"
scripts/stop.sh
scripts/demo.sh run "$out/predictive" 60
jq -e '.profile == "demo" and .verified_rps == 60 and
  (.node_uid | length > 0) and (.order_image_id | length > 0)' "$out/predictive/capacity.json"
jq -se 'map(.ready) | index(2) as $up |
  .[0] == 1 and $up != null and (.[$up+1:] | index(1) != null)' "$out/predictive/samples.jsonl"
kubectl -n "$ns" get deploy/order-service -o json | jq -e '.spec.replicas == 1'
scripts/cleanup.sh "$DEMO_CONTEXT:$ns"
scripts/cleanup.sh "$DEMO_CONTEXT:$ns"
kubectl -n "$ns" get secret/portable-sentinel configmap/portable-sentinel
kubectl -n "$ns" get deploy -o json | jq -e '.items | length == 0'
kubectl -n "$ns" get hpa -o json | jq -e '.items | length == 0'
