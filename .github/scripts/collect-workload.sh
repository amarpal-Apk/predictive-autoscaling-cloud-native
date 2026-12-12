#!/usr/bin/env bash
set -euo pipefail

output="$(realpath "$1")"
project="remote-trace-${GITHUB_RUN_ID:-$$}-${GITHUB_RUN_ATTEMPT:-1}"
scratch=$(mktemp -d)
prometheus=
collector=
# The database and its ephemeral volume are private to this collection run.
export DB_PASSWORD
DB_PASSWORD=$(openssl rand -hex 24)
compose=(docker compose -p "$project" -f infrastructure/docker/compose.yaml)
cleanup() {
  if [[ -n "$collector" ]]; then kill "$collector" 2>/dev/null || true; fi
  if [[ -n "$prometheus" ]]; then docker rm -f "$prometheus" >/dev/null || true; fi
  "${compose[@]}" down -v >/dev/null || true
  rm -rf "$scratch"
}
trap cleanup EXIT

chmod 755 "$scratch"
cat > "$scratch/prometheus.yml" <<'YAML'
global:
  scrape_interval: 5s
scrape_configs:
  - job_name: order-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["order-service:8080"]
YAML
chmod 644 "$scratch/prometheus.yml"
cp load-tests/k6/ramp-up.js "$scratch/workload.js"
cp load-tests/k6/workload-target.js "$scratch/workload-target.js"
chmod 644 "$scratch/workload.js" "$scratch/workload-target.js"

"${compose[@]}" up --build -d --wait --wait-timeout 120
prometheus=$(docker run -d --network "${project}_default" -p 127.0.0.1:19090:9090 \
  -v "$scratch/prometheus.yml:/etc/prometheus/prometheus.yml:ro" prom/prometheus:v3.5.0)
curl --noproxy 127.0.0.1 -fsS --max-time 5 --retry 10 --retry-delay 1 --retry-all-errors http://127.0.0.1:19090/-/ready
for _ in {1..15}; do
  targets=$(curl --noproxy 127.0.0.1 -fsS --max-time 5 http://127.0.0.1:19090/api/v1/targets)
  if jq -e 'any(.data.activeTargets[]; .health == "up")' <<< "$targets" >/dev/null; then break; fi
  sleep 1
done
jq -e 'any(.data.activeTargets[]; .health == "up")' <<< "$targets" >/dev/null
printf '%s\n' "$(git rev-parse HEAD)" > "$output/source-commit.txt"
date -u +%FT%TZ > "$output/collector-start-utc.txt"

python3 -u - "$output" > "$output/collector.log" 2>&1 <<'PY' &
import io
from pathlib import Path
import runpy
import sys
sys.stdin = io.StringIO("ramp-up\n120\n")
module = runpy.run_path("experiments/scripts/collect-metrics.py")
collector = module["main"]
collector.__globals__.update(
    PROMETHEUS_URL="http://127.0.0.1:19090",
    OUTPUT_DIR=Path(sys.argv[1]),
)
collector()
PY
collector=$!
for _ in {1..15}; do
  if [[ -s "$output/ramp-up-traffic.csv" ]]; then break; fi
  kill -0 "$collector"
  sleep 1
done
test -s "$output/ramp-up-traffic.csv"
date -u +%FT%TZ > "$output/k6-start-utc.txt"
status=0
docker run --rm --user 0:0 --network "${project}_default" \
  -e BASE_URL=http://order-service:8080 -e NO_PROXY=order-service -e no_proxy=order-service \
  -v "$scratch:/scripts:ro" -v "$output:/results" grafana/k6:0.57.0 \
  run --summary-export /results/k6-summary.json /scripts/workload.js > "$output/k6.log" 2>&1 || status=$?
printf '%s\n' "$status" > "$output/k6-exit-code.txt"
date -u +%FT%TZ > "$output/k6-end-utc.txt"
wait "$collector"
collector=
test "$status" -eq 0
jq -e '.metrics.http_reqs.count > 0 and .metrics.checks.fails == 0' "$output/k6-summary.json"
python3 - "$output/ramp-up-traffic.csv" <<'PY'
import csv
import math
import sys
with open(sys.argv[1], newline="", encoding="utf-8") as stream:
    rows = list(csv.DictReader(stream))
assert any(row["request_rate_rps"] and math.isfinite(float(row["request_rate_rps"]))
           and float(row["request_rate_rps"]) > 0 for row in rows), "No positive collected rate"
print(f"Collected {len(rows)} rows; missing telemetry remains blank")
PY
