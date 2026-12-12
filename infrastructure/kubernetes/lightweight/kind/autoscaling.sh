#!/usr/bin/env bash
set -euo pipefail
out=$1
root=infrastructure/kubernetes/lightweight
namespace=predictive-autoscaling
account="system:serviceaccount:$namespace:prediction-service"
forward_pid=
k() { kubectl -n "$namespace" "$@"; }

finish() {
  local status=$?
  printf '%s\n' "$status" > "$out/autoscaling-exit-status.txt"
  if [[ -n "$forward_pid" ]]; then kill "$forward_pid" 2>/dev/null || true; fi
  k logs job/hello-smoke > "$out/autoscaling-last-k6.log" 2>&1 || true
}
trap finish EXIT

one_ready_pod() {
  k get pods -l app=order-service -o json | jq -e '
    .items | length == 1 and all(.[]; .metadata.deletionTimestamp == null
      and .status.containerStatuses[0].ready == true
      and .status.containerStatuses[0].restartCount == 0)'
}
wait_for_one_pod() {
  for _ in {1..45}; do
    if one_ready_pod > /dev/null; then return; fi
    sleep 2
  done
  echo "Order Service did not settle at one ready pod" >&2
  k get pods -l app=order-service -o wide >&2
  return 1
}

scaling() { curl -fsS --max-time 3 http://127.0.0.1:18091/scaling; }
wait_state() {
  local name=$1 filter=$2 state
  for _ in {1..95}; do
    if state=$(scaling 2>/dev/null); then
      printf '%s\n' "$state" | jq -c . >> "$out/scaling-$name.jsonl"
      if jq -e "$filter" <<< "$state" > /dev/null; then
        jq . <<< "$state" > "$out/scaling-$name.json"
        return
      fi
    fi
    sleep 2
  done
  echo "Timed out waiting for scaling state $name" >&2
  tail -1 "$out/scaling-$name.jsonl" >&2 || true
  return 1
}

start_load() {
  local rate=$1 seconds=$2 p95=$3 minimum=$4
  k apply -f <(sed -e "s/value: \"20\"/value: \"$rate\"/" \
    -e "s/value: \"90s\"/value: \"${seconds}s\"/" \
    -e "s/value: \"250\"/value: \"$p95\"/" \
    -e "s/value: \"1\"/value: \"$minimum\"/" \
    -e 's/preAllocatedVUs: rate > 20 ? 8 : 4/preAllocatedVUs: rate > 20 ? 20 : 4/' \
    -e 's/maxVUs: rate > 20 ? 16 : 8/maxVUs: rate > 20 ? 50 : 8/' "$root/load.yaml")
}
finish_load() {
  k wait --for=condition=complete job/hello-smoke --timeout=180s
  k logs job/hello-smoke | tee "$out/$1.log"
  k delete job hello-smoke
}

# Start from the frozen Deployment, with one ready pod and observer-only RBAC.
k scale deploy/order-service --replicas=1
k rollout status deploy/order-service --timeout=180s
wait_for_one_pod
k get deployment order-service -o json > "$out/calibration-deployment.json"
k exec deploy/order-service -- sh -ec '
  cat /sys/fs/cgroup/cpu.max /sys/fs/cgroup/memory.max
  tr "\000" " " < /proc/1/cmdline
' | tee "$out/calibration-runtime.txt"
awk 'NR==1 {cpu=($1*5==$2)} NR==2 {mem=($1==268435456)}
  END {exit !(cpu && mem)}' "$out/calibration-runtime.txt"
grep -F -- '-Xms32m -Xmx96m -XX:+UseSerialGC -XX:ActiveProcessorCount=1' "$out/calibration-runtime.txt"
k auth can-i get deployment/order-service --subresource=scale --as="$account"
[[ $(k auth can-i update deployment/order-service --subresource=scale --as="$account" || true) == no ]]
[[ $(k auth can-i get secrets --as="$account" || true) == no ]]
one_ready_pod
start_load 70 60 50 4158
finish_load capacity-70rps
one_ready_pod
printf '%s\n' '70 RPS verified for one replica in this Kind run' | tee "$out/capacity-verdict.txt"

# Qualification above gates this opt-in. Exercise a real API 403 before adding
# the writer binding. The extra 10% reserve is specific to this integration trial.
k set env deploy/prediction-service SCALING_MODE=live SAFE_CAPACITY_RPS=70 \
  "CAPACITY_EVIDENCE=kind-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}" SCALING_EXTRA_HEADROOM=0.10
k rollout status deploy/prediction-service --timeout=120s
k port-forward svc/prediction-service 18091:8090 > "$out/autoscaling-forward.log" 2>&1 &
forward_pid=$!
start_load 70 175 250 12127
wait_state denied '.events | any(.[]; .desired_replicas == 2 and .result == "api_error" and .error == 403)'
k get deploy/order-service -o json | jq -e '.spec.replicas == 1'
k apply -f "$root/optional/predictive-write.yaml"
k auth can-i update deployment/order-service --subresource=scale --as="$account"
[[ $(k auth can-i update deployment/prediction-service --subresource=scale --as="$account" || true) == no ]]
[[ $(k auth can-i update deployment/order-service --as="$account" || true) == no ]]
wait_state up '.events | any(.[]; .previous_replicas == 1 and .desired_replicas == 2 and .result == "applied")'
wait_state ready '.ready_replicas == 2'
ready_at=$(date -u +%FT%TZ)
jq -n --slurpfile up "$out/scaling-up.json" --arg ready "$ready_at" '
  def epoch: sub("\\.[0-9]+\\+00:00$"; "Z") | fromdateiso8601;
  ($up[0].events | map(select(.result == "applied" and .desired_replicas == 2)) | last) as $request
  | {scale_requested_at: $request.timestamp, ready_observed_at: $ready,
     ready_detection_seconds: (($ready | fromdateiso8601) - ($request.timestamp | epoch))}
' > "$out/readiness-timing.json"
wait_state ready-telemetry '.ready_replicas == 2 and .current_request_rate_rps != null'
finish_load scaling-high

# With both pods ready, disable the predictor's Prometheus Service temporarily.
# Keep demand low and ensure stale telemetry holds two replicas.
k patch service prometheus --type=merge -p '{"spec":{"selector":{"app":"unavailable-for-test"}}}'
start_load 5 135 250 668
wait_state stale '.reason == "metrics_missing_stale_or_incomplete" and .ready_replicas == 2'
sleep 22
scaling | jq -e 'select(.reason == "metrics_missing_stale_or_incomplete" and .configured_replicas == 2)' > "$out/scaling-stale-held.json"
k get deploy/order-service -o json | jq -e '.spec.replicas == 2'
k patch service prometheus --type=merge -p '{"spec":{"selector":{"app":"prometheus"}}}'
wait_state down '.events | any(.[]; .previous_replicas == 2 and .desired_replicas == 1 and .result == "applied")'
wait_state final '.ready_replicas == 1 and .configured_replicas == 1'
finish_load scaling-low
curl -fsS http://127.0.0.1:18091/metrics > "$out/autoscaling-metrics.txt"
curl -fsS http://127.0.0.1:18091/dashboard > "$out/autoscaling-dashboard.html"
jq -c '.events[] | select(.result == "applied" or .result == "api_error")' "$out/scaling-final.json"
cat "$out/readiness-timing.json"

# Restore observer-only mode before the existing reactive HPA and PostgreSQL checks.
k set env deploy/prediction-service SCALING_MODE- SAFE_CAPACITY_RPS- CAPACITY_EVIDENCE- SCALING_EXTRA_HEADROOM-
k rollout status deploy/prediction-service --timeout=120s

# Replay a high forecast with low current demand against the actual scale API.
# The deployed application is an observer while the test supplies telemetry.
k exec -i deploy/prediction-service -- python -B - <<'PYTEST' | tee "$out/forecast-replay.json"
import json
from ml.autoscaling import Controller, Kubernetes, Settings

api = Kubernetes()
settings = Settings(mode="live", evidence="qualified-kind-replay")
controller = Controller(settings, api, clock=lambda: 90)
controller.started = 0
controller.evaluate(lambda: {
    "metrics_fresh": True, "scraped_replicas": 1, "prediction_available": True,
    "current_request_rate_rps": 20, "predicted_request_rate_rps": 75,
})
event = controller.snapshot()["events"][-1]
assert event["reason"] == "forecast_scale_up" and event["result"] == "applied", event
assert api.replicas().desired == 2
print(json.dumps(event))
PYTEST
k delete rolebinding prediction-service-writer
k scale deploy/order-service --replicas=1
k rollout status deploy/order-service --timeout=180s
