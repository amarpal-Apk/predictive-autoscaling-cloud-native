#!/usr/bin/env bash
# shellcheck source=scripts/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

case "${1:-}" in
  check) [[ $# == 1 ]] || die 'Usage: scripts/present.sh check' ;;
  run) [[ $# == 2 ]] || die 'Usage: scripts/present.sh run QUALIFICATION_DIRECTORY' ;;
  *) die 'Usage: scripts/present.sh check | run QUALIFICATION_DIRECTORY' ;;
esac

for command in git sha256sum mktemp tee; do need "$command"; done
mkdir -p "${DEMO_EVIDENCE_DIR:-rehearsal}"
out=$(mktemp -d "${DEMO_EVIDENCE_DIR:-rehearsal}/$(date -u +%Y%m%dT%H%M%SZ)-present-XXXXXX")
printf 'Presentation evidence: %s\n' "$out"
context
require_owner
printf 'Active context: %s | Namespace: %s\n' "$(kubectl config current-context)" "$ns" | tee "$out/context.txt"
git rev-parse HEAD > "$out/source.txt"
api="/api/v1/namespaces/$ns/services"
child=
restore=false

finish() {
  local rc=$?
  trap - EXIT
  trap '' INT TERM
  if [[ -n $child ]]; then
    kill -TERM -- "-$child" 2>/dev/null || true
    wait "$child" 2>/dev/null || true
  fi
  if $restore; then
    k --request-timeout=10s logs job/demo-stability > "$out/final-load.log" 2>&1 || true
    if ! scripts/stop.sh > "$out/recovery.log" 2>&1; then
      cat "$out/recovery.log" >&2
      printf 'Recovery could not restore FIXED. Inspect the cluster and rerun scripts/stop.sh.\n' >&2
      if (( rc == 0 )); then rc=1; fi
    fi
  fi
  k --request-timeout=10s get events --sort-by=.lastTimestamp > "$out/events.txt" 2>&1 || true
  printf '%s\n' "$rc" > "$out/exit-status.txt"
  rm -f "$KUBECONFIG_TEMP"
  exit "$rc"
}

snapshot() {
  k --request-timeout=8s get --raw "$api/prediction-service:8090/proxy/status" |
    jq -c '{
      time: .sample_timestamp, healthy, metrics_fresh, status, model_version,
      forecast_available: .prediction_available, current_rps: .current_request_rate_rps,
      forecast_rps: .predicted_request_rate_rps, forecast_target: .target_forecast_timestamp,
      mode: .scaling.operating_mode, desired: .scaling.desired_replicas,
      ready: .scaling.ready_replicas, events: (.scaling.events // [] | .[-3:])
    }'
}

trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

scripts/status.sh 2>&1 | tee "$out/preflight.log"
cp "${DEMO_IMAGE_RECEIPT:?Missing image receipt}" "$out/image-ids.txt"
actual=$(k exec deploy/prediction-service -- sha256sum /app/model.json)
actual=${actual%% *}
expected=$(sha256sum experiments/results/hello-linear-20261211T111143Z/model.json)
[[ $actual == "${expected%% *}" ]] || die 'The deployed model hash differs from the trained model in this checkout.'
printf 'Verified trained model SHA256: %s\n' "$actual" | tee "$out/model.txt"
printf 'Native dashboard: http://127.0.0.1:8090/dashboard (start scripts/demo.sh html in another terminal)\n'
k get hpa | tee "$out/hpa.txt"
for (( attempt=1; attempt<=12; attempt++ )); do
  if row=$(snapshot 2>>"$out/telemetry-errors.log"); then
    printf '%s\n' "$row" | tee -a "$out/telemetry.jsonl"
    if jq -e '.healthy and .metrics_fresh and .forecast_available' <<<"$row" >/dev/null; then break; fi
  fi
  if (( attempt == 12 )); then die 'Forecast unavailable. Wait for consecutive scrapes or use the recorded fallback.'; fi
  sleep 5
done
[[ $1 == run ]] || exit 0

need setsid
receipt=$(realpath "$2")
[[ -f $receipt/capacity.json ]] || die 'Supply the node-specific qualification directory.'
capacity=$(jq -er '.verified_rps | select(. == 60 or . == 70)' "$receipt/capacity.json")
[[ -z $(k get job,configmap demo-stability --ignore-not-found -o name) ]] ||
  die 'An existing demo-stability Job or ConfigMap must be inspected before starting a new presentation.'
restore=true
demo predictive "$receipt" 2>&1 | tee "$out/mode-transition.log"
cp "$receipt/capacity.json" "$out/capacity.json"
setsid python3 "$root/demo/soak.py" "$out/load" --mode PREDICTIVE --capacity "$capacity" --minutes 5 --load-only   >"$out/live-load.log" 2>&1 &
child=$!
while kill -0 "$child" 2>/dev/null; do
  if row=$(snapshot 2>>"$out/telemetry-errors.log"); then
    printf '%s\n' "$row" | tee -a "$out/telemetry.jsonl"
  fi
  sleep 5
done
rc=0
wait "$child" || rc=$?
child=
if (( rc != 0 )); then
  tail -20 "$out/live-load.log" >&2
  exit "$rc"
fi
jq -se 'map(.ready) | index(2) as $up |
  .[0] == 1 and $up != null and (.[$up+1:] | index(1) != null)' "$out/load/samples.jsonl" >/dev/null ||
  die 'The live run did not observe a complete 1 → 2 → 1 Ready-replica cycle.'
printf 'Observed a live 1 → 2 → 1 Ready-replica cycle. The session now returns to FIXED.\n'
