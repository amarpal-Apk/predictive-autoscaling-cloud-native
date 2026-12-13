#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
namespace=predictive-autoscaling
lock=order-service-mode-transition
writer=prediction-service-writer
account="system:serviceaccount:$namespace:prediction-service"
k() { kubectl -n "$namespace" "$@"; }
source "$root/capacity-identity.sh"

usage() {
  echo "Usage: $0 FIXED|REACTIVE|PREDICTIVE [qualification-directory]" >&2
  exit 2
}

mode=${1:-}
case "$mode" in
  FIXED|REACTIVE) [[ $# == 1 ]] || usage ;;
  PREDICTIVE)
    [[ $# == 2 && -f "$2/capacity.json" ]] || usage
    receipt="$2/capacity.json"
    capacity=$(jq -er '.verified_rps | numbers | select(isfinite and . > 0)' "$receipt")
    evidence=$(basename "$(realpath "$2")")
    identity=$(capacity_identity)
    jq -e --argjson identity "$identity" '
      .profile == "demo" and .node_uid == $identity.node_uid and
      .order_image_id == $identity.order_image_id' "$receipt" >/dev/null ||
      { echo "Calibration receipt does not match the ready image, node, or demo profile" >&2; exit 1; }
    [[ $(k get cm order-service -o jsonpath='{.data.SPRING_PROFILES_ACTIVE}') == demo ]]
    k get deploy order-service -o json | jq -e '
      .spec.template.spec.containers[0] |
      ((.env // []) | all(.[]; .name != "SPRING_PROFILES_ACTIVE" and .name != "DB_HOST" and .name != "DB_PASSWORD")) and
      (.resources.requests | .cpu == "50m" and .memory == "128Mi" and .["ephemeral-storage"] == "64Mi") and
      (.resources.limits | .cpu == "200m" and .memory == "256Mi" and .["ephemeral-storage"] == "256Mi")' >/dev/null
    k exec deploy/order-service -- cat /sys/fs/cgroup/cpu.max /sys/fs/cgroup/memory.max |
      awk 'NR==1 {cpu=($1*5==$2)} NR==2 {mem=($1==268435456)} END {exit !(cpu && mem)}'
    ;;
  *) usage ;;
esac

target_hpas() {
  k get hpa -o json | jq -r '
    .items[] | select(.spec.scaleTargetRef.kind == "Deployment"
      and .spec.scaleTargetRef.name == "order-service") | .metadata.name'
}

# Serialize switches from separate terminals in the same namespace. A failed
# switch leaves the remaining write authority visible in RBAC/HPA resources.
k create configmap "$lock" --from-literal="mode=$mode" >/dev/null
unlock() { k delete configmap "$lock" --ignore-not-found >/dev/null; }
trap unlock EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Revoke the permission before changing pods. Wait for the old writer pod to
# stop before enabling HPA, and identify HPAs by their target, including aliases.
k delete rolebinding "$writer" --ignore-not-found
[[ $(k auth can-i update deployment/order-service --subresource=scale --as="$account" || true) == no ]]
existing=$(target_hpas)
if [[ -n "$existing" ]]; then
  while IFS= read -r hpa; do
    k delete hpa "$hpa" --wait --timeout=60s
  done <<< "$existing"
fi
existing=$(target_hpas)
[[ -z "$existing" ]]
k set env deploy/prediction-service SCALING_MODE=dry-run CAPACITY_EVIDENCE- SAFE_CAPACITY_RPS-
k rollout status deploy/prediction-service --timeout=120s

case "$mode" in
  FIXED)
    k scale deployment/order-service --replicas=1
    k rollout status deployment/order-service --timeout=180s
    ;;
  REACTIVE)
    kubectl wait --for=condition=Available apiservice/v1beta1.metrics.k8s.io --timeout=60s
    k apply -f "$root/optional/hpa.yaml"
    ;;
  PREDICTIVE)
    k scale deployment/order-service --replicas=1
    k rollout status deploy/order-service --timeout=180s
    # Activate the new controller before granting write authority. Its startup
    # cooldown and HPA detection remain in force after the rollout.
    k set env deploy/prediction-service SCALING_MODE=live "SAFE_CAPACITY_RPS=$capacity" "CAPACITY_EVIDENCE=$evidence"
    k rollout status deploy/prediction-service --timeout=120s
    existing=$(target_hpas)
    [[ -z "$existing" ]]
    k apply -f "$root/optional/predictive-write.yaml"
    ;;
esac
printf 'Order Service mode: %s\n' "$mode"
