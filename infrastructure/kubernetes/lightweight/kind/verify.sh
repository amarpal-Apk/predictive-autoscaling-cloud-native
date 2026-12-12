#!/usr/bin/env bash
set -euo pipefail
root=infrastructure/kubernetes/lightweight
namespace=predictive-autoscaling
mkdir -p "${RUNNER_TEMP:-/tmp}/lightweight-results"
out=$(mktemp -d "${RUNNER_TEMP:-/tmp}/lightweight-results/kind-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
printf '%s\n' "$out" > "${RUNNER_TEMP:-/tmp}/lightweight-results-dir"
forward_pids=()
cleanup() {
  local status=$?
  printf '%s\n' "$status" > "$out/exit-status.txt"
  if (( ${#forward_pids[@]} )); then kill "${forward_pids[@]}" 2>/dev/null || true; fi
}
trap cleanup EXIT

k() { kubectl -n "$namespace" "$@"; }
retry() {
  for attempt in {1..45}; do
    if "$@"; then return 0; fi
    sleep 2
  done
  return 1
}

{
  git rev-parse HEAD
  kubectl version
  docker info --format 'cgroup driver={{.CgroupDriver}} version={{.CgroupVersion}}'
  docker image inspect --format '{{.RepoTags}} {{.Id}}' order-service:lightweight prediction-service:lightweight
} > "$out/inputs.txt"

kubectl apply -f "$root/kind/metrics-server.yaml"
kubectl apply -f "$root/order.yaml"
kubectl apply -f "$root/base"
kubectl apply -f "$root/optional/grafana.yaml"
for deployment in order-service prometheus prediction-service grafana; do
  k rollout status "deployment/$deployment" --timeout=240s
done
kubectl wait --for=condition=Available apiservice/v1beta1.metrics.k8s.io --timeout=180s
retry k top pods
k get pods -o json | jq -r '.items[] | .metadata.name as $pod | .status.containerStatuses[] | [$pod, .image, .imageID] | @tsv' >> "$out/inputs.txt"
k port-forward service/prometheus 19090:9090 > "$out/prometheus-forward.log" 2>&1 &
forward_pids+=("$!")
k port-forward service/prediction-service 18090:8090 > "$out/prediction-forward.log" 2>&1 &
forward_pids+=("$!")

query() {
  curl -fsS --get --data-urlencode "query=$1" http://127.0.0.1:19090/api/v1/query
}
check_targets() {
  query 'up{job="order-service"}' | jq -e --argjson replicas "$1" '
    .data.result | length == $replicas and all(.[]; .value[1] == "1") and
    ([.[].metric.pod] | unique | length == $replicas)'
}
check_traffic() {
  query 'sum by(pod) (rate(http_server_requests_seconds_count{job="order-service",uri="/api/hello",status="200"}[30s])) > 0' |
    jq -e --argjson replicas "$1" '.data.result | length == $replicas'
}
check_prediction() {
  curl -fsS --max-time 3 http://127.0.0.1:18090/predict |
    jq -e 'select(.prediction_available and .metrics_fresh)'
}
check_prediction_scrape() {
  query 'up{job="prediction-service"} == 1' | jq -e '.data.result | length == 1'
}
snapshot_cgroups() {
  local pod id pid path target_app=${1:-}
  while read -r pod id; do
    pid=$(docker exec lightweight-control-plane crictl inspect "${id#containerd://}" | jq -er '.info.pid')
    path=$(docker exec lightweight-control-plane cat "/proc/$pid/cgroup" | cut -d: -f3)
    printf '\n%s %s\n' "$pod" "$(date -u +%FT%TZ)"
    for file in cpu.max cpu.stat memory.max memory.current memory.events; do
      printf '%s\n' "$file"
      docker exec lightweight-control-plane cat "/sys/fs/cgroup$path/$file"
    done
  done < <(kubectl get pods -A -o json | jq -r --arg app "$target_app" '
    .items[] | select(.metadata.namespace == "predictive-autoscaling" or .metadata.labels["k8s-app"] == "metrics-server")
    | select($app == "" or .metadata.labels.app == $app)
    | .metadata.name as $pod | .status.containerStatuses[]?
    | select(.state.running) | [$pod, .containerID] | @tsv')
}
retry check_prediction_scrape
k exec deploy/prediction-service -- python -c '
import json
import urllib.request
with urllib.request.urlopen("http://grafana:3000/api/datasources/uid/prometheus/health", timeout=5) as response:
    assert json.load(response)["status"] == "OK"
'

if [[ ${1:-regression} == dashboard ]]; then
  # App and Prometheus are ready. No HPA or writer is enabled in this cluster.
  # A connection can hit a disappearing endpoint during the deliberate scale-down.
  # Keep the zero-error smoke and benchmark thresholds outside this transition test.
  kubectl apply -f <(sed -e 's/value: "90s"/value: "180s"/' \
    -e "s/checks: \['rate==1'\]/checks: ['rate>=0.999']/" \
    -e "s/http_req_failed: \['rate==0'\]/http_req_failed: ['rate<=0.001']/" "$root/load.yaml")
  k port-forward service/grafana 18093:3000 > "$out/grafana-forward.log" 2>&1 &
  forward_pids+=("$!")
  retry curl -fsS http://127.0.0.1:18093/api/health
  snapshot_cgroups grafana > "$out/grafana-cgroups-before.txt"
  (
    status=0
    "$DASHBOARD_TEST_PYTHON" "$root/kind/grafana-check.py" "$out" > "$out/grafana-browser.log" 2>&1 || status=$?
    printf '%s\n' "$status" > "$out/grafana-exit-status.txt"
    snapshot_cgroups grafana > "$out/grafana-cgroups-after.txt"
    k top pods -l app=grafana --containers > "$out/grafana-resources.txt"
    k get pods -l app=grafana -o json | jq -e '
      .items | length == 1 and all(.[].status.containerStatuses[]; .restartCount == 0)' > "$out/grafana-restarts.txt"
    cat "$out/grafana-browser.log"
    exit "$status"
  ) &
  grafana_check=$!
  forward_pids+=("$grafana_check")
  browser_status=0
  "$DASHBOARD_TEST_PYTHON" "$root/kind/dashboard-check.py" "$out" 2>&1 |
    tee "$out/dashboard-browser.log" || browser_status=$?
  printf '%s\n' "$browser_status" > "$out/dashboard-exit-status.txt"
  [[ "$browser_status" == 0 ]]
  wait "$grafana_check"
  kubectl delete -f "$root/optional/grafana.yaml"
  curl -fsS http://127.0.0.1:18090/dashboard > "$out/html-dashboard-without-grafana.html"
  retry check_prediction_scrape
  k wait --for=condition=complete job/hello-smoke --timeout=200s
  k logs job/hello-smoke | tee "$out/dashboard-load.log"
  exit 0
fi

if [[ ${1:-regression} == reactive ]]; then
  bash "$root/kind/reactive.sh" "$out"
  exit 0
fi

for replicas in 1 2; do
  k scale deployment/order-service --replicas="$replicas"
  k rollout status deployment/order-service --timeout=180s
  retry check_targets "$replicas"
  k apply -f "$root/load.yaml"
  retry k wait --for=condition=Ready pod -l job-name=hello-smoke --timeout=45s
  snapshot_cgroups > "$out/cgroups-$replicas-start.txt"
  retry check_traffic "$replicas"
  retry check_prediction > "$out/forecast-$replicas.json"
  snapshot_cgroups > "$out/cgroups-$replicas-load.txt"
  k top pods --containers > "$out/resources-$replicas.txt"
  k wait --for=condition=complete job/hello-smoke --timeout=150s
  k logs job/hello-smoke | tee "$out/k6-$replicas.log"
  k get pods -o json | jq -e 'all(.items[].status.containerStatuses[]; .restartCount == 0)'
  query 'up' > "$out/targets-$replicas.json"
  k delete job hello-smoke
done

bash "$root/kind/autoscaling.sh" "$out"

# Switch the existing Deployment to full mode after demo checks.
k create secret generic order-database --from-literal=DB_PASSWORD=orders-kind-smoke
k apply -f "$root/optional/postgres.yaml"
k rollout status deploy/postgres --timeout=180s
k set env deployment/order-service --from=secret/order-database DB_HOST=postgres SPRING_PROFILES_ACTIVE=default
k rollout status deploy/order-service --timeout=180s
k exec -i deploy/prediction-service -- python - http://order-service:8080 < .github/scripts/check-order-service.py | tee "$out/postgres-smoke.log"
k exec deploy/prediction-service -- python -c '
import urllib.request
with urllib.request.urlopen("http://order-service:8080/actuator/health/readiness", timeout=5) as response:
    assert response.status == 200
'
