#!/usr/bin/env bash
set -euo pipefail
out=$1
root=infrastructure/kubernetes/lightweight
namespace=predictive-autoscaling
account="system:serviceaccount:$namespace:prediction-service"
dashboard_pid=
proxy="/api/v1/namespaces/$namespace/services/prediction-service:8090/proxy"
k() { kubectl -n "$namespace" "$@"; }
switch() { bash "$root/switch-mode.sh" "$@"; }

finish() {
  local status=$?
  if [[ -n "$dashboard_pid" ]]; then kill "$dashboard_pid" 2>/dev/null || true; fi
  printf '%s\n' "$status" > "$out/reactive-exit-status.txt"
  k get hpa,deploy,pods -o wide > "$out/reactive-final-cluster.txt" 2>&1 || true
  k logs job/hello-smoke > "$out/reactive-last-k6.log" 2>&1 || true
}
trap finish EXIT

wait_mode() {
  local mode=$1 status
  for _ in {1..35}; do
    if status=$(k get --raw "$proxy/status" 2>/dev/null) &&
      jq -e --arg mode "$mode" '.scaling.operating_mode == $mode' <<<"$status" >/dev/null; then
      jq . <<<"$status" > "$out/mode-$mode.json"
      k get --raw "$proxy/metrics" > "$out/mode-$mode.prom"
      grep -Fx "order_autoscaling_operating_mode{mode=\"$mode\"} 1" "$out/mode-$mode.prom"
      return
    fi
    sleep 2
  done
  echo "The predictor did not report operating mode $mode" >&2
  return 1
}

check_no_predictive_writes() {
  [[ $(k auth can-i update deployment/order-service --subresource=scale --as="$account" || true) == no ]]
  k get --raw "$proxy/status" | jq -e '
    .scaling.mode == "dry-run" and (.scaling.event_counters.applied // 0) == 0' >/dev/null
}

start_load() {
  local rate=$1 seconds=$2 p95=${3:-250} reuse=${4:-false} preallocated=0 minimum=$(( $1 * $2 * 99 / 100 ))
  # Avoid provisioning additional VUs during the browser/scale-up burst.
  if [[ -n "$dashboard_pid" && "$rate" -gt 20 ]]; then preallocated=16; fi
  k apply -f <(sed -e "s/value: \"20\"/value: \"$rate\"/" \
    -e "s/value: \"90s\"/value: \"${seconds}s\"/" \
    -e "s/value: \"1\"/value: \"$minimum\"/" \
    -e "s/value: \"250\"/value: \"$p95\"/" \
    -e "s/value: \"false\"/value: \"$reuse\"/" \
    -e "s/value: \"0\"/value: \"$preallocated\"/" "$root/load.yaml")
}

sample_hpa() {
  local phase=$1 hpa deployment cpu
  hpa=$(k get hpa order-service -o json)
  deployment=$(k get deploy order-service -o json)
  cpu=$(k get --raw "/apis/metrics.k8s.io/v1beta1/namespaces/$namespace/pods")
  jq -cn --arg at "$(date -u +%FT%TZ)" --arg phase "$phase" \
    --argjson hpa "$hpa" --argjson deployment "$deployment" --argjson cpu "$cpu" '
    {at: $at, phase: $phase, configured: $deployment.spec.replicas,
     ready: ($deployment.status.readyReplicas // 0),
     hpa_desired: ($hpa.status.desiredReplicas | if . == 0 then null else . end),
     utilization: ($hpa.status.currentMetrics[0].resource.current.averageUtilization // null),
     average_cpu: ($hpa.status.currentMetrics[0].resource.current.averageValue // null),
     pods: [$cpu.items[] | select(.metadata.name | startswith("order-service-"))
       | {name: .metadata.name, usage: .containers[0].usage.cpu, window}]}' |
    tee -a "$out/reactive-samples.jsonl" |
    jq -e '.configured >= 1 and .configured <= 2 and .ready <= 2
      and (.hpa_desired == null or (.hpa_desired >= 1 and .hpa_desired <= 2))' >/dev/null
}

watch_load() {
  local rate=$1 seconds=$2 label=$3 state
  start_load "$rate" "$seconds"
  for _ in {1..65}; do
    sample_hpa "$label"
    state=$(k get job hello-smoke -o json | jq -r '
      [.status.conditions[]? | select(.status == "True" and (.type == "Complete" or .type == "Failed"))
       | .type] | first // ""')
    case "$state" in
      Complete|Failed)
        k logs job/hello-smoke | tee "$out/reactive-$label.log"
        [[ "$state" == Complete ]] || return 1
        k delete job hello-smoke
        return
        ;;
    esac
    sleep 5
  done
  echo "Timed out during HPA workload stage $label" >&2
  return 1
}

fixed_load() {
  local rate=$1 seconds=$2 label=$3 p95=${4:-250} reuse=${5:-false} state
  start_load "$rate" "$seconds" "$p95" "$reuse" || return
  for _ in {1..30}; do
    state=$(k get job hello-smoke -o json | jq -r '
      [.status.conditions[]? | select(.status == "True" and (.type == "Complete" or .type == "Failed"))
       | .type] | first // ""') || return
    case "$state" in
      Complete|Failed)
        k logs job/hello-smoke | tee "$out/reactive-$label.log" || return
        k delete job hello-smoke || return
        [[ "$state" == Complete ]]
        return
        ;;
    esac
    sleep 4
  done
  echo "Timed out during the fixed workload stage $label" >&2
  return 1
}

switch FIXED
wait_mode FIXED
check_no_predictive_writes
k get deploy/order-service -o json | jq -e '.spec.replicas == 1 and .status.readyReplicas == 1'
[[ $(k get hpa -o json | jq '.items | length') == 0 ]]

# Keep cold-start CPU out of the quiet-load comparison before enabling HPA.
fixed_load 5 60 fixed-warmup

switch REACTIVE
wait_mode REACTIVE
check_no_predictive_writes
kubectl get apiservice v1beta1.metrics.k8s.io -o json > "$out/metrics-api.json"
jq -e '.status.conditions | any(.type == "Available" and .status == "True")' "$out/metrics-api.json"
k get hpa order-service -o json > "$out/hpa.json"
jq -e '.spec | .minReplicas == 1 and .maxReplicas == 2 and
  .metrics[0].resource.name == "cpu" and .metrics[0].resource.target.averageUtilization == 50' "$out/hpa.json"
k get deploy order-service -o json | jq -e '.spec.template.spec.containers[0].resources.requests.cpu == "50m"'

watch_load 5 35 warmup
jq -se 'any(.[]; .phase == "warmup" and .utilization != null and (.pods | length) >= 1)
  and all(.[]; .phase != "warmup" or .configured == 1)' "$out/reactive-samples.jsonl"
if [[ -n ${DASHBOARD_TEST_PYTHON:-} ]]; then
  "$DASHBOARD_TEST_PYTHON" "$root/kind/dashboard-check.py" "$out" > "$out/dashboard-browser.log" 2>&1 &
  dashboard_pid=$!
fi
watch_load 70 190 high-70
jq -se 'any(.[]; .phase == "high-70" and .configured == 2 and .ready == 2)' "$out/reactive-samples.jsonl"
check_no_predictive_writes

watch_load 5 135 recovery
jq -se 'any(.[]; .phase == "recovery" and .configured == 1 and .ready == 1)' "$out/reactive-samples.jsonl"
check_no_predictive_writes
for attempt in {1..25}; do
  if k get --raw "$proxy/predict" 2>/dev/null |
    jq -e '.prediction_available and .metrics_fresh' > "$out/reactive-forecast.txt"; then
    break
  fi
  if [[ "$attempt" == 25 ]]; then
    echo "Forecast did not recover after HPA scale-down" >&2
    exit 1
  fi
  sleep 2
done
if [[ -n "$dashboard_pid" ]]; then
  browser_status=0
  wait "$dashboard_pid" || browser_status=$?
  dashboard_pid=
  printf '%s\n' "$browser_status" > "$out/dashboard-exit-status.txt"
  cat "$out/dashboard-browser.log"
  [[ "$browser_status" == 0 ]]
fi
k describe hpa order-service > "$out/reactive-hpa-events.txt"

# Qualify the predictive handoff only after measuring the HPA. Reuse HTTP
# connections for this stage, matching the original capacity calibration.
switch FIXED
k exec deploy/order-service -- cat /sys/fs/cgroup/cpu.max /sys/fs/cgroup/memory.max |
  tee "$out/reactive-calibration-limits.txt" |
  awk 'NR==1 {cpu=($1*5==$2)} NR==2 {mem=($1==268435456)} END {exit !(cpu && mem)}'
safe_rate=70
if ! fixed_load 70 60 qualification-70 50 true; then
  safe_rate=60
  fixed_load 60 60 qualification-60 50 true
fi
k get pods -l app=order-service -o json | jq -e '
  .items | length == 1 and all(.[].status.containerStatuses[]; .restartCount == 0)'
printf '%s RPS verified for one replica in this Kind run\n' "$safe_rate" | tee "$out/capacity-verdict.txt"
switch PREDICTIVE "$safe_rate" "kind-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}"
wait_mode PREDICTIVE
[[ $(k get hpa -o json | jq '.items | length') == 0 ]]
k auth can-i update deployment/order-service --subresource=scale --as="$account"

switch REACTIVE
wait_mode REACTIVE
check_no_predictive_writes

switch FIXED
wait_mode FIXED
check_no_predictive_writes
k get deploy/order-service -o json | jq -e '.spec.replicas == 1 and .status.readyReplicas == 1'
[[ $(k get hpa -o json | jq '.items | length') == 0 ]]

jq -s 'group_by(.phase) | map({phase: .[0].phase,
  min_cpu_utilization: (map(.utilization | numbers) | min),
  max_cpu_utilization: (map(.utilization | numbers) | max),
  replica_counts: (map(.configured) | unique), ready_counts: (map(.ready) | unique)})' \
  "$out/reactive-samples.jsonl" | tee "$out/reactive-summary.json"
