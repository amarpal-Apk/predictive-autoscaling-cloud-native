#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../../../.."
root=infrastructure/kubernetes/lightweight
ns=predictive-autoscaling
proxy="/api/v1/namespaces/$ns/services"
k() { kubectl -n "$ns" "$@"; }
switch() { bash "$root/switch-mode.sh" "$@"; }

demo_profile() {
  [[ "$(k get cm order-service -o jsonpath='{.data.SPRING_PROFILES_ACTIVE}')" == demo ]] || return 1
  k get deploy order-service -o json | jq -e '
    .spec.template.spec.containers[0].env // [] |
    all(.[]; .name != "DB_HOST" and .name != "DB_PASSWORD" and .name != "SPRING_PROFILES_ACTIVE")' >/dev/null
}

resources() {
  printf 'WSL memory\n'
  free -h
  printf '\nRepository and K3s disk\n'
  if [[ -d /var/lib/rancher/k3s ]]; then df -h . /var/lib/rancher/k3s; else df -h .; fi
  printf '\nCPU and cgroup filesystem\n'
  lscpu | awk -F: '/^CPU\(s\)|^Model name/{print}'
  stat -fc %T /sys/fs/cgroup
}

rollout() {
  for component in order-service prometheus prediction-service; do
    k rollout status "deploy/$component" --timeout=180s
  done
}

frozen_limits() {
  k get deploy order-service -o json | jq -e '
    .spec.template.spec.containers[0].resources |
    .requests.cpu == "50m" and .limits.cpu == "200m" and
    .requests.memory == "128Mi" and .limits.memory == "256Mi" and
    .requests["ephemeral-storage"] == "64Mi" and .limits["ephemeral-storage"] == "256Mi"'
  k exec deploy/order-service -- cat /sys/fs/cgroup/cpu.max /sys/fs/cgroup/memory.max |
    awk 'NR==1 {cpu=($1*5==$2)} NR==2 {mem=($1==268435456)} END {exit !(cpu && mem)}'
  k exec deploy/order-service -- cat /proc/1/cmdline | tr '\000' ' ' |
    grep -F -- '-Xms32m -Xmx96m -XX:+UseSerialGC -XX:ActiveProcessorCount=1'
}

preflight() {
  resources
  kubectl wait --for=condition=Ready node --all --timeout=45s
  kubectl get nodes -o json | jq -e '.items | length == 1'
  kubectl wait --for=condition=Available apiservice/v1beta1.metrics.k8s.io --timeout=60s
  demo_profile
  rollout
  frozen_limits
  k get deployment -o json | jq -r '.items[]|[.metadata.name, .spec.template.spec.containers[0].image]|@tsv'
  k get pods -o json | jq -e '
    [.items[] | select(.metadata.labels.app == "order-service" or .metadata.labels.app == "prometheus"
                        or .metadata.labels.app == "prediction-service")] |
    length >= 3 and all(.[]; all(.status.containerStatuses[]; .ready and .imageID != ""))'
  k top pods --containers
  k get --raw "$proxy/order-service:8080/proxy/actuator/health/readiness" | jq -e '.status == "UP"'
  k get --raw "$proxy/order-service:8080/proxy/api/hello" | grep -Fx 'Hello World!'
  k get --raw "$proxy/prometheus:9090/proxy/api/v1/query?query=up%7Bjob%3D%22order-service%22%7D" |
    jq -e '.status == "success" and (.data.result | length > 0 and all(.[]; .value[1] == "1"))'
  k get --raw "$proxy/prediction-service:8090/proxy/status" |
    jq -e '{model_version, status, metrics_fresh, prediction_available,
            capacity_verified: .scaling.capacity_verified, mode: .scaling.operating_mode}
           | select(.model_version != null and .status != "invalid_model")'
  k get --raw "$proxy/prediction-service:8090/proxy/dashboard" | grep -io -m 1 'Predictive Autoscaling'
  printf '\nInitial checks passed. Run warm-up, capacity qualification and the local stability gate before the live session.\n'
}

case "${1:-}" in
  resources) resources ;;
  deploy)
    if k get deployment order-service -o name --ignore-not-found | grep -q .; then
      demo_profile || { echo "Existing Order Service is not in the demo profile. Use a dedicated context." >&2; exit 1; }
    fi
    kubectl apply -f "$root/order.yaml"
    kubectl apply -f "$root/base"
    rollout
    switch FIXED
    ;;
  preflight) preflight ;;
  fixed) demo_profile; switch FIXED ;;
  reactive) demo_profile; switch FIXED; switch REACTIVE ;;
  predictive)
    demo_profile
    frozen_limits
    receipt=${2:?Pass the local qualification directory}
    capacity=$(jq -er '.verified_rps | select(. == 60 or . == 70)' "$receipt/capacity.json")
    node_uid=$(kubectl get nodes -o json | jq -er '.items | select(length==1) | .[0].metadata.uid')
    [[ "$(jq -r '.node_uid' "$receipt/capacity.json")" == "$node_uid" ]]
    [[ "$(jq -r '.order_image_id' "$receipt/capacity.json")" == "$(k get pods -l app=order-service -o json |
      jq -er '[.items[].status.containerStatuses[]|select(.name=="order-service")|.imageID] | unique | select(length==1)|.[0]')" ]]
    switch FIXED
    switch PREDICTIVE "$capacity" "$(basename "$receipt")"
    ;;
  html) k port-forward --address 127.0.0.1 svc/prediction-service 8090:8090 ;;
  grafana-on)
    kubectl apply -f "$root/optional/grafana.yaml"
    k rollout status deploy/grafana --timeout=180s
    ;;
  grafana) k port-forward --address 127.0.0.1 svc/grafana 3000:3000 ;;
  grafana-off) kubectl delete -f "$root/optional/grafana.yaml" --ignore-not-found ;;
  watch) k get pods -l app=order-service -w ;;
  stop-load) k delete job demo-stability --ignore-not-found ;;
  clean-load) k delete job,configmap demo-stability --ignore-not-found ;;
  cleanup)
    demo_profile
    switch FIXED
    k delete job,configmap demo-stability --ignore-not-found
    kubectl delete -f "$root/optional/grafana.yaml" --ignore-not-found
    kubectl delete -f "$root/base" --ignore-not-found
    k delete deploy,svc,configmap order-service --ignore-not-found
    ;;
  *)
    echo "Usage: $0 resources|deploy|preflight|fixed|reactive|predictive DIR|html|grafana-on|grafana|grafana-off|watch|stop-load|clean-load|cleanup" >&2
    exit 2
    ;;
esac
