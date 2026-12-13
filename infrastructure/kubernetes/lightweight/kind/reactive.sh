#!/usr/bin/env bash
set -euo pipefail
out=$1
root=infrastructure/kubernetes/lightweight
namespace=predictive-autoscaling
account="system:serviceaccount:$namespace:prediction-service"
proxy="/api/v1/namespaces/$namespace/services/prediction-service:8090/proxy"
k() { kubectl -n "$namespace" "$@"; }
switch() { bash "$root/switch-mode.sh" "$@"; }

finish() {
  local status=$?
  printf '%s\n' "$status" > "$out/reactive-exit-status.txt"
  k get hpa,deploy,pods -o wide > "$out/reactive-final-cluster.txt" 2>&1 || true
  k describe hpa order-service > "$out/reactive-final-hpa.txt" 2>&1 || true
  k get events --field-selector involvedObject.kind=HorizontalPodAutoscaler -o json > "$out/reactive-hpa-events.json" 2>&1 || true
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
  local rate=$1 seconds=$2 p95=${3:-250} reuse=${4:-false} minimum=$(( $1 * $2 * 99 / 100 ))
  # Target each variable by name. A global value replacement can turn a
  # 1 RPS recovery rate into MIN_REQUESTS after substituting OFFERED_RPS.
  k apply -f <(sed \
    -e "/name: OFFERED_RPS/{n;s/value: .*/value: \"$rate\"/;}" \
    -e "/name: DURATION/{n;s/value: .*/value: \"${seconds}s\"/;}" \
    -e "/name: MIN_REQUESTS/{n;s/value: .*/value: \"$minimum\"/;}" \
    -e "/name: P95_MS/{n;s/value: .*/value: \"$p95\"/;}" \
    -e "/name: CONNECTION_REUSE/{n;s/value: .*/value: \"$reuse\"/;}" \
    -e 's/preAllocatedVUs: rate > 20 ? 8 : 4/preAllocatedVUs: rate > 20 ? 20 : 4/' \
    -e 's/maxVUs: rate > 20 ? 16 : 8/maxVUs: rate > 20 ? 50 : 8/' "$root/load.yaml")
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
# With HPA inactive, wait for fresh idle CPU rather than using a fixed delay
# or assuming 5 RPS consumes less than its utilization target.
for attempt in {1..42}; do
  cpu=$(k get --raw "/apis/metrics.k8s.io/v1beta1/namespaces/$namespace/pods")
  jq -c --arg at "$(date -u +%FT%TZ)" '{at:$at,items:.items}' <<<"$cpu" >> "$out/reactive-fixed-idle.jsonl"
  if jq -e '
    [.items[] | select(.metadata.name | startswith("order-service-")) |
      .containers[] | select(.name == "order-service") |
      .usage.cpu | if endswith("n") then rtrimstr("n") | tonumber
        elif endswith("u") then (rtrimstr("u") | tonumber) * 1000
        elif endswith("m") then (rtrimstr("m") | tonumber) * 1000000
        else tonumber * 1000000000 end] |
    length == 1 and .[0] < 12000000' <<<"$cpu" >/dev/null; then
    break
  fi
  if [[ "$attempt" == 42 ]]; then
    echo "FIXED CPU did not settle below 12m before enabling HPA" >&2
    exit 1
  fi
  sleep 5
done

switch REACTIVE
wait_mode REACTIVE
check_no_predictive_writes
kubectl get apiservice v1beta1.metrics.k8s.io -o json > "$out/metrics-api.json"
jq -e '.status.conditions | any(.type == "Available" and .status == "True")' "$out/metrics-api.json"
k get hpa order-service -o json > "$out/hpa.json"
jq -e '.spec | .minReplicas == 1 and .maxReplicas == 2 and
  .metrics[0].resource.name == "cpu" and .metrics[0].resource.target.averageUtilization == 50' "$out/hpa.json"
k get deploy order-service -o json | jq -e '.spec.template.spec.containers[0].resources.requests.cpu == "50m"'

# Preserve every observed HPA transition. A 70 RPS stage must reach two
# Ready pods and record an actual HPA increase.
[[ $(k get hpa -o json | jq '.items | length') == 1 ]]
watch_load 70 190 high-70
jq -se 'any(.[]; .phase == "high-70" and .configured == 2 and .ready == 2)' "$out/reactive-samples.jsonl"
k get events --field-selector involvedObject.kind=HorizontalPodAutoscaler,reason=SuccessfulRescale -o json |
  jq -e 'any(.items[]; .involvedObject.name == "order-service" and (.message | contains("New size: 2")))' >/dev/null
check_no_predictive_writes

watch_load 1 250 recovery
jq -se 'any(.[]; .phase == "recovery" and .configured == 1 and .ready == 1)' "$out/reactive-samples.jsonl"
k get events --field-selector involvedObject.kind=HorizontalPodAutoscaler,reason=SuccessfulRescale -o json |
  jq -e 'any(.items[]; .involvedObject.name == "order-service" and (.message | contains("New size: 1")))' >/dev/null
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
source "$root/capacity-identity.sh"
capacity_identity | jq --argjson rate "$safe_rate" '. + {verified_rps:$rate,profile:"demo"}' > "$out/capacity.json"
switch PREDICTIVE "$out"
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
