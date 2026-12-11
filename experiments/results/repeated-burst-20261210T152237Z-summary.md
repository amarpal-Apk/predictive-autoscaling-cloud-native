# Milestone 5 repeated-burst experiment

- **Run ID:** `20261210T152237Z`
- **Validation:** `passed_with_warnings`
- **Dataset:** `experiments/datasets/repeated-burst-20261210T152237Z-traffic.csv`
- **Configured active duration:** 320 seconds
- **Collector duration:** 380 seconds
- **Sample interval:** 5 seconds
- **Samples collected:** 76 of 76 expected
- **Estimated missing interior sample slots:** 0
- **Observed dataset span:** 374.950493 seconds
- **Collector started (UTC):** 2026-12-10T15:22:40.751908+00:00
- **Collector finished (UTC):** 2026-12-10T15:29:00.775365+00:00
- **k6 first iteration (UTC):** 2026-12-10T15:22:42.908000+00:00
- **k6 last iteration (UTC):** 2026-12-10T15:28:02.209000+00:00
- **k6 start delay (seconds):** 2.156092

## Configured workload

- Executor: `ramping-arrival-rate`
- Start rate: 3 RPS
- Stage targets (configured, not measured): 30s -> 3 RPS, 5s -> 20 RPS, 10s -> 20 RPS, 5s -> 3 RPS, 30s -> 3 RPS, 30s -> 3 RPS, 5s -> 20 RPS, 10s -> 20 RPS, 5s -> 3 RPS, 30s -> 3 RPS, 30s -> 3 RPS, 5s -> 20 RPS, 10s -> 20 RPS, 5s -> 3 RPS, 30s -> 3 RPS, 30s -> 3 RPS, 5s -> 20 RPS, 10s -> 20 RPS, 5s -> 3 RPS, 30s -> 3 RPS
- k6 script: `load-tests/k6/m5-repeated-burst.js`
- Target URL: `http://host.docker.internal:8080/api/test`
- VUs: 10 preallocated, 40 maximum
- Collector command: `experiments/scripts/collect-metrics-m5.py --workload repeated-burst --run-id 20261210T152237Z`
- Collector Docker command: `docker run --rm -v <repo>:/workspace -w /workspace python:3.12-slim python experiments/scripts/collect-metrics-m5.py --workload <workload> --run-id <run-id>`
- k6 invocation (executable and argument vector): `["C:\\Users\\ajita\\AppData\\Local\\Programs\\DockerDesktop\\resources\\bin\\docker.exe", "run", "--rm", "--pull=never", "-v", "D:\\Mtech-project\\load-tests\\k6:/scripts:ro", "-v", "D:\\Mtech-project\\experiments\\results:/results", "-e", "BASE_URL=http://host.docker.internal:8080", "sha256:70af91f86cd8e142e0544a4edaf79835a80033f71974b92edd5ac36fd4442a7b", "run", "--summary-export=/results/.repeated-burst-20261210T152237Z-73d833500e5e4263ba230bd6037e2164-k6.json", "/scripts/m5-repeated-burst.js"]`
- k6 process started / finished: 2026-12-10T15:22:41.2826955+00:00 / 2026-12-10T15:28:06.1363955+00:00
- k6 exit code: 0

## Measured outcomes

| Source/measurement | Result |
|---|---:|
| k6 completed HTTP requests | 1965 |
| k6 completed iterations | 1965 |
| k6 dropped iterations | 14 |
| k6 dropped iterations source | exported counter |
| k6 HTTP failure rate | 0 |
| k6 HTTP failure count | 0 |
| k6 check passes | 1965 |
| k6 check failures | 0 |
| k6 HTTP latency P95 (ms) | 29.26651199999993 |
| Prometheus API rate summary | {'count': 76, 'min': 0.0, 'median': 6.291539402509864, 'max': 7.638585770405936, 'mean': 5.174224553866164} |
| Prometheus service-wide rate summary | {'count': 75, 'min': 0.27273719044328887, 'median': 6.691639087900499, 'max': 7.9113924050632916, 'mean': 5.470878593399184} |
| Prometheus API HTTP failures per second | {'count': 76, 'min': 0.0, 'median': 0.0, 'max': 0.0, 'mean': 0.0} |
| Prometheus API p95 latency (ms) | {'count': 75, 'min': 0.9499999999999998, 'median': 0.9755501222493888, 'max': 1.3631484999999999, 'mean': 1.0326854496973608} |
| Prometheus service-wide p95 latency (ms) | {'count': 76, 'min': 0.9911057692307691, 'median': 1.6650507187499994, 'max': 11.534334249999997, 'mean': 3.288080511812938} |

Configured arrival rates are targets, not observed throughput. Prometheus rates use a rolling one-minute window sampled every five seconds; they are not exact five-second request counts.

## Collection diagnostics

- Missing cells by metric: `{"request_rate_rps": 1, "api_request_rate_rps": 0, "api_http_failures_rps": 0, "api_p95_latency_ms": 1, "request_p95_latency_ms": 0, "total_requests": 0, "jvm_memory_mb": 0, "process_cpu_usage": 0, "system_cpu_usage": 0}`
- HTTP preflight endpoints: `{"api": "http://host.docker.internal:8080/api/test", "prometheus_readiness": "http://host.docker.internal:9090/-/ready", "actuator": "http://host.docker.internal:8080/actuator/prometheus"}`
- Verified labels: `{"counter_metric": "http_server_requests_seconds_count", "counter_labels_verified": ["job", "uri", "status"], "api_uri": "/api/test", "observed_status_values": ["200"], "histogram_metric": "http_server_requests_seconds_bucket", "histogram_labels_verified": ["job", "uri", "le"]}`
- Interruptions: `[]`
- Query warnings: 2 (see validation JSON for timestamps and messages)

### PromQL

- request_rate_rps: `sum(rate(http_server_requests_seconds_count{job="order-service"}[1m]))`
- api_request_rate_rps: `sum(rate(http_server_requests_seconds_count{ job="order-service", uri="/api/test" }[1m]))`
- api_http_failures_rps: `( sum(rate(http_server_requests_seconds_count{ job="order-service", uri="/api/test", status=~"[1-5][0-9][0-9]", status!~"2.." }[1m])) or ( 0 * sum(rate(http_server_requests_seconds_count{ job="order-service", uri="/api/test", status=~"[1-5][0-9][0-9]" }[1m])) unless sum(http_server_requests_seconds_count{ job="order-service", uri="/api/test", status=~"[1-5][0-9][0-9]", status!~"2.." }) ) ) unless sum(http_server_requests_seconds_count{ job="order-service", uri="/api/test", status!~"[1-5][0-9][0-9]" })`
- api_p95_latency_ms: `1000 * histogram_quantile( 0.95, sum by (le) ( rate(http_server_requests_seconds_bucket{ job="order-service", uri="/api/test" }[1m]) ) )`
- request_p95_latency_ms: `1000 * histogram_quantile( 0.95, sum by (le) ( rate(http_server_requests_seconds_bucket{ job="order-service" }[1m]) ) )`
- total_requests: `sum(http_server_requests_seconds_count{job="order-service"})`
- jvm_memory_mb: `sum(jvm_memory_used_bytes{job="order-service"}) / 1024 / 1024`
- process_cpu_usage: `max(process_cpu_usage{job="order-service"})`
- system_cpu_usage: `max(system_cpu_usage{job="order-service"})`
- api_total_requests_baseline: `sum(http_server_requests_seconds_count{ job="order-service", uri="/api/test" })`
- preflight_counter_labels: `count by (uri, status) ( http_server_requests_seconds_count{ job="order-service", uri="/api/test" } )`
- preflight_histogram_labels: `count by (uri, le) ( http_server_requests_seconds_bucket{ job="order-service", uri="/api/test" } )`
- preflight_scrape_health: `min(up{job="order-service"} and (time() - timestamp(up{job="order-service"}) <= 15))`

## Validation reasons

- Collector recorded 2 Prometheus query warning(s).
- One or more metric cells are missing; blank CSV values remain missing and were not replaced with zero.
- k6 reported dropped iterations.

## Limitations

- One local service instance and one run do not establish production capacity or generalization.
- Prometheus rates are rolling estimates and scrape/query times are not perfectly synchronized.
- No predictive autoscaling claim is made by this experiment.
