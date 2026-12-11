# Milestone 5 variable experiment

- **Run ID:** `20261210T160926Z`
- **Validation:** `passed_with_warnings`
- **Dataset:** `experiments/datasets/variable-20261210T160926Z-traffic.csv`
- **Configured active duration:** 360 seconds
- **Collector duration:** 420 seconds
- **Sample interval:** 5 seconds
- **Samples collected:** 84 of 84 expected
- **Estimated missing interior sample slots:** 0
- **Observed dataset span:** 414.943544 seconds
- **Collector started (UTC):** 2026-12-10T16:09:30.394739+00:00
- **Collector finished (UTC):** 2026-12-10T16:16:30.488499+00:00
- **k6 first iteration (UTC):** 2026-12-10T16:09:32.271000+00:00
- **k6 last iteration (UTC):** 2026-12-10T16:15:31.874000+00:00
- **k6 start delay (seconds):** 1.876261

## Configured workload

- Executor: `ramping-arrival-rate`
- Start rate: 3 RPS
- Stage targets (configured, not measured): 45s -> 3 RPS, 45s -> 8 RPS, 45s -> 14 RPS, 45s -> 6 RPS, 45s -> 18 RPS, 45s -> 8 RPS, 45s -> 12 RPS, 45s -> 3 RPS
- k6 script: `load-tests/k6/m5-variable.js`
- Target URL: `http://host.docker.internal:8080/api/test`
- VUs: 10 preallocated, 40 maximum
- Collector command: `experiments/scripts/collect-metrics-m5.py --workload variable --run-id 20261210T160926Z`
- Collector Docker command: `docker run --rm -v <repo>:/workspace -w /workspace python:3.12-slim python experiments/scripts/collect-metrics-m5.py --workload <workload> --run-id <run-id>`
- k6 invocation (executable and argument vector): `["C:\\Users\\ajita\\AppData\\Local\\Programs\\DockerDesktop\\resources\\bin\\docker.exe", "run", "--rm", "--pull=never", "-v", "D:\\Mtech-project\\load-tests\\k6:/scripts:ro", "-v", "D:\\Mtech-project\\experiments\\results:/results", "-e", "BASE_URL=http://host.docker.internal:8080", "sha256:70af91f86cd8e142e0544a4edaf79835a80033f71974b92edd5ac36fd4442a7b", "run", "--summary-export=/results/.variable-20261210T160926Z-c9e2de7b2a1544e1b486c4e0cb39f028-k6.json", "/scripts/m5-variable.js"]`
- k6 process started / finished: 2026-12-10T16:09:30.8677195+00:00 / 2026-12-10T16:15:48.4581853+00:00
- k6 exit code: 0

## Measured outcomes

| Source/measurement | Result |
|---|---:|
| k6 completed HTTP requests | 3240 |
| k6 completed iterations | 3240 |
| k6 dropped iterations | 0 |
| k6 dropped iterations source | omitted counter in successful pinned legacy export |
| k6 HTTP failure rate | 0 |
| k6 HTTP failure count | 0 |
| k6 check passes | 3240 |
| k6 check failures | 0 |
| k6 HTTP latency P95 (ms) | 8.875774899999998 |
| Prometheus API rate summary | {'count': 83, 'min': 0.0, 'median': 9.146784986907187, 'max': 14.674861798079721, 'mean': 7.6802301201703225} |
| Prometheus service-wide rate summary | {'count': 84, 'min': 0.27276198788936773, 'median': 9.437736398021531, 'max': 14.947628745999419, 'mean': 7.985169890795313} |
| Prometheus API HTTP failures per second | {'count': 83, 'min': 0.0, 'median': 0.0, 'max': 0.0, 'mean': 0.0} |
| Prometheus API p95 latency (ms) | {'count': 83, 'min': 0.9499999999999998, 'median': 0.9782527881040891, 'max': 4.543829249999998, 'mean': 1.058703457602357} |
| Prometheus service-wide p95 latency (ms) | {'count': 83, 'min': 0.9838680926916221, 'median': 1.290746892857142, 'max': 1127.4289151500004, 'mean': 17.653006233089695} |

Configured arrival rates are targets, not observed throughput. Prometheus rates use a rolling one-minute window sampled every five seconds; they are not exact five-second request counts.

## Collection diagnostics

- Missing cells by metric: `{"request_rate_rps": 0, "api_request_rate_rps": 1, "api_http_failures_rps": 1, "api_p95_latency_ms": 1, "request_p95_latency_ms": 1, "total_requests": 0, "jvm_memory_mb": 2, "process_cpu_usage": 0, "system_cpu_usage": 0}`
- HTTP preflight endpoints: `{"api": "http://host.docker.internal:8080/api/test", "prometheus_readiness": "http://host.docker.internal:9090/-/ready", "actuator": "http://host.docker.internal:8080/actuator/prometheus"}`
- Verified labels: `{"counter_metric": "http_server_requests_seconds_count", "counter_labels_verified": ["job", "uri", "status"], "api_uri": "/api/test", "observed_status_values": ["200"], "histogram_metric": "http_server_requests_seconds_bucket", "histogram_labels_verified": ["job", "uri", "le"]}`
- Interruptions: `[]`
- Query warnings: 7 (see validation JSON for timestamps and messages)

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

- Collector recorded 7 Prometheus query warning(s).
- One or more metric cells are missing; blank CSV values remain missing and were not replaced with zero.

## Limitations

- One local service instance and one run do not establish production capacity or generalization.
- Prometheus rates are rolling estimates and scrape/query times are not perfectly synchronized.
- No predictive autoscaling claim is made by this experiment.
