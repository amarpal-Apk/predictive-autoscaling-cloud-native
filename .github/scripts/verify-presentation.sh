#!/usr/bin/env bash
set -euo pipefail
ns=predictive-autoscaling
root=infrastructure/kubernetes/lightweight
k() { kubectl -n "$ns" "$@"; }
fixed() {
  k get deploy/order-service -o json | jq -e '.spec.replicas == 1 and .status.readyReplicas == 1'
  k get hpa,job -o json | jq -e '.items | length == 0'
  ! k get rolebinding prediction-service-writer >/dev/null 2>&1
}
out="$RUNNER_TEMP/presentation-results"
mkdir -p "$out"
export DEMO_EVIDENCE_DIR="$out" DEMO_CONTEXT=kind-lightweight DEMO_RUNTIME=kind
export DEMO_IMAGE_RECEIPT="$RUNNER_TEMP/images/lightweight-images.ids"
bash -n scripts/present.sh
shellcheck -x --severity=warning scripts/present.sh
kubectl apply -f "$root/kind/metrics-server.yaml"
scripts/setup.sh
scripts/start.sh
fixed

if DEMO_CONTEXT=wrong scripts/present.sh check >"$out/wrong-context.log" 2>&1; then exit 1; fi
grep -F 'does not match' "$out/wrong-context.log"
bad_ids="$out/wrong-image.ids"
sed -E 's/sha256:[a-f0-9]{64}/sha256:0000000000000000000000000000000000000000000000000000000000000000/g' "$DEMO_IMAGE_RECEIPT" > "$bad_ids"
if DEMO_IMAGE_RECEIPT="$bad_ids" scripts/present.sh check >"$out/wrong-image.log" 2>&1; then exit 1; fi
grep -F 'Verify and import the correct bundle.' "$out/wrong-image.log"
scripts/present.sh check
scripts/demo.sh reactive
k get hpa order-service | tee "$out/reactive-hpa.txt"
scripts/stop.sh
fixed

scripts/demo.sh qualify "$out/qualified" 60
mkdir "$out/wrong-receipt"
jq '.node_uid = "different-node"' "$out/qualified/capacity.json" > "$out/wrong-receipt/capacity.json"
if scripts/present.sh run "$out/wrong-receipt" >"$out/wrong-receipt.log" 2>&1; then exit 1; fi
grep -F 'Calibration receipt does not match' "$out/wrong-receipt.log"
fixed

scripts/present.sh run "$out/qualified" >"$out/interruption.log" 2>&1 &
presentation=$!
for (( attempt=1; attempt<=90; attempt++ )); do
  if [[ -n $(k get job demo-stability --ignore-not-found -o name) ]]; then break; fi
  kill -0 "$presentation"
  sleep 2
done
k get job demo-stability
kill -TERM "$presentation"
rc=0
wait "$presentation" || rc=$?
[[ $rc == 143 ]]
printf '%s\n' "$rc" > "$out/interruption-exit-status.txt"
fixed

scripts/present.sh run "$out/qualified"
fixed
# Hold the loopback port open to verify a forwarding failure leaves FIXED intact.
python3 -m http.server 8090 --bind 127.0.0.1 >"$out/occupied-port.log" 2>&1 &
listener=$!
trap 'kill "$listener" 2>/dev/null || true' EXIT
for (( attempt=1; attempt<=20; attempt++ )); do
  if curl -fsS http://127.0.0.1:8090/ >/dev/null; then break; fi
  sleep 1
done
kill -0 "$listener"
if scripts/demo.sh html >"$out/forward-failure.log" 2>&1; then exit 1; fi
grep -F 'address already in use' "$out/forward-failure.log"
kill "$listener"
wait "$listener" || true
trap - EXIT
fixed

k scale deploy/prometheus --replicas=0
k rollout status deploy/prometheus --timeout=90s
if scripts/present.sh check >"$out/missing-prometheus.log" 2>&1; then exit 1; fi
k scale deploy/prometheus --replicas=1
k rollout status deploy/prometheus --timeout=90s
scripts/start.sh

kubectl -n kube-system scale deploy/metrics-server --replicas=0
kubectl -n kube-system rollout status deploy/metrics-server --timeout=90s
if scripts/present.sh check >"$out/missing-metrics.log" 2>&1; then exit 1; fi
kubectl -n kube-system scale deploy/metrics-server --replicas=1
kubectl wait --for=condition=Available apiservice/v1beta1.metrics.k8s.io --timeout=120s
fixed

k create configmap presentation-sentinel --from-literal=retained=yes
scripts/cleanup.sh "$DEMO_CONTEXT:$ns"
k get configmap presentation-sentinel -o json | jq -e '.data.retained == "yes"'
