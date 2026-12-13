#!/usr/bin/env bash
# Shared checks for the portable demo scripts.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root=infrastructure/kubernetes/lightweight
ns=predictive-autoscaling
owner=demo.predictive-autoscaling/managed
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null || die "Install $1 using your Ubuntu package manager or approved tooling, then retry."; }
k() { kubectl -n "$ns" "$@"; }
demo() { bash "$root/demo/demo.sh" "$@"; }
soak() { python3 "$root/demo/soak.py" "$@"; }

host_checks() {
  local cpus memory available disk
  for tool in kubectl jq python3 curl lscpu free awk df nproc stat git; do need "$tool"; done
  [[ $(uname -m) == x86_64 ]] || die 'The validated application bundle requires x86-64.'
  [[ $(stat -fc %T /sys/fs/cgroup) == cgroup2fs ]] || die 'Enable cgroup v2 before starting the demo.'
  cpus=$(nproc)
  memory=$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)
  available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
  disk=$(df -Pk . | awk 'END {print $4}')
  printf 'Host: %s logical CPUs, %s MiB RAM, %s MiB free in the checkout filesystem.\n' \
    "$cpus" "$((memory / 1024))" "$((disk / 1024))"
  ((cpus >= 2 && memory >= 3500000 && disk >= 5242880)) ||
    die 'Provide at least 2 logical CPUs, a 4 GiB RAM allocation (3.34 GiB visible) and 5 GiB free disk. Check the runtime filesystem separately if mounted elsewhere.'
  ((available >= 1572864)) ||
    die 'Less than 1.5 GiB RAM is currently available in Linux. Pause competing workloads and retry.'
  free -h
}

context() {
  need kubectl
  need jq
  [[ -n ${DEMO_CONTEXT:-} ]] || die 'Set DEMO_CONTEXT to the name of your dedicated K3s or Kind context.'
  [[ $(kubectl config current-context) == "$DEMO_CONTEXT" ]] ||
    die "Current context does not match DEMO_CONTEXT=$DEMO_CONTEXT. Select the dedicated demo kubeconfig."
  # Pin all child commands to the confirmed context and keep credentials private.
  local config
  umask 077
  config=$(mktemp)
  trap 'rm -f "$KUBECONFIG_TEMP"' EXIT
  export KUBECONFIG_TEMP="$config"
  kubectl config view --context "$DEMO_CONTEXT" --raw --minify --flatten > "$config"
  export KUBECONFIG="$config"
  local nodes
  nodes=$(kubectl --request-timeout=15s get nodes -o json) ||
    die 'Cannot reach the selected cluster. Check K3s or Kind and the kubeconfig.'
  jq -e '.items | length == 1' <<<"$nodes" >/dev/null || die 'The demo requires exactly one node.'
  jq -e '.items[0].status.nodeInfo.architecture == "amd64" and
    (.items[0].status.conditions | any(.type == "Ready" and .status == "True") and
    all(.[]; if (.type | endswith("Pressure")) then .status == "False" else true end))' \
    <<<"$nodes" >/dev/null || die 'The node must be Ready, amd64 and free of resource pressure.'
  printf 'Selected context: %s\n' "$DEMO_CONTEXT"
}

namespace() { kubectl get namespace "$ns" --ignore-not-found -o json; }

require_owner() {
  local existing
  existing=$(namespace)
  jq -e --arg key "$owner" '.metadata.annotations[$key] == "true"' <<<"$existing" >/dev/null ||
    die 'This namespace is not owned by the portable demo. Use a fresh dedicated cluster.'
}

claim() {
  local existing
  existing=$(namespace)
  if [[ -z $existing ]]; then
    # Creation and ownership are atomic. Do not adopt an existing namespace.
    jq -n --arg ns "$ns" --arg key "$owner" '{apiVersion:"v1",kind:"Namespace",
      metadata:{name:$ns,annotations:{($key):"true"}}}' | kubectl create -f -
  fi
  require_owner
}

metrics_ready() {
  kubectl wait --for=condition=Available apiservice/v1beta1.metrics.k8s.io --timeout=120s ||
    die 'Metrics API unavailable. Check packaged K3s Metrics Server or the repository Kind overlay.'
}

prediction_ready() {
  k get --raw "/api/v1/namespaces/$ns/services/prediction-service:8090/proxy/health" |
    jq -e '.healthy and .metrics_fresh' >/dev/null
}

verify_images() {
  local phase=$1 receipt=${DEMO_IMAGE_RECEIPT:-} tag deployment expected actual ref node items
  [[ -f $receipt ]] || die 'Set DEMO_IMAGE_RECEIPT to the verified lightweight-images.ids file.'
  case "${DEMO_RUNTIME:-}" in
    k3s) need k3s; need sudo ;;
    kind)
      need docker
      node=$(kubectl get nodes -o jsonpath='{.items[0].metadata.name}')
      ;;
    *) die 'Set DEMO_RUNTIME to k3s or kind.' ;;
  esac
  for deployment in order-service prediction-service; do
    tag="$deployment:lightweight"
    expected=$(awk -v tag="$tag" '$1 == tag {print $2}' "$receipt")
    [[ $expected =~ ^sha256:[[:xdigit:]]{64}$ ]] || die "Invalid image receipt for $tag."
    if [[ $phase == imported ]]; then
      items="docker.io/library/$tag"
    else
      items=$(k get pods -l "app=$deployment" -o json | jq -er --arg name "$deployment" '
        [.items[] | select(.metadata.deletionTimestamp == null)] | select(length > 0) |
        map([.status.containerStatuses[]? | select(.name == $name)]) |
        select(all(.[]; length == 1 and .[0].ready and .[0].imageID != "")) | .[][0].imageID')
    fi
    while read -r ref; do
      ref=${ref#*://}
      if [[ $DEMO_RUNTIME == k3s ]]; then
        actual=$(sudo k3s crictl inspecti "$ref" | jq -er '.status.id') ||
          die "Cannot resolve $ref in local K3s containerd."
      else
        actual=$(docker exec "$node" crictl inspecti "$ref" | jq -er '.status.id') ||
          die "Cannot resolve $ref in the Kind node."
      fi
      [[ $expected == "$actual" ]] || die "$tag has $actual, expected $expected. Verify and import the correct bundle."
      printf '%s %s %s\n' "$phase" "$tag" "$actual"
    done <<<"$items"
  done
}
