#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
namespace=predictive-autoscaling
lock=order-service-mode-transition
writer=prediction-service-writer
account="system:serviceaccount:$namespace:prediction-service"
k() { kubectl -n "$namespace" "$@"; }

usage() {
  echo "Usage: $0 FIXED|REACTIVE|PREDICTIVE [safe-capacity-rps calibration-run-id]" >&2
  exit 2
}

mode=${1:-}
case "$mode" in
  FIXED|REACTIVE) [[ $# == 1 ]] || usage ;;
  PREDICTIVE)
    [[ $# == 3 && -n ${3//[[:space:]]/} ]] || usage
    jq -en --arg capacity "$2" '$capacity | tonumber | isfinite and . > 0' >/dev/null || usage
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
    # Activate the new controller before granting write authority. Its startup
    # cooldown and HPA detection remain in force after the rollout.
    k set env deploy/prediction-service SCALING_MODE=live "SAFE_CAPACITY_RPS=$2" "CAPACITY_EVIDENCE=$3"
    k rollout status deploy/prediction-service --timeout=120s
    existing=$(target_hpas)
    [[ -z "$existing" ]]
    k apply -f "$root/optional/predictive-write.yaml"
    ;;
esac
printf 'Order Service mode: %s\n' "$mode"
