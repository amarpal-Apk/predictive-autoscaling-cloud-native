# Milestone 5 ramp-up experiment

- **Run ID:** `20261210T155121Z`
- **Validation:** `passed_with_warnings`
- **Dataset:** `experiments/datasets/ramp-up-20261210T155121Z-traffic.csv`
- **Configured active duration:** 240 seconds
- **Collector duration:** 300 seconds
- **Sample interval:** 5 seconds
- **Samples collected:** 60 of 60 expected
- **Estimated missing interior sample slots:** 0
- **Observed dataset span:** 294.972874 seconds
- **Collector started (UTC):** 2026-12-10T15:51:26.107189+00:00
- **Collector finished (UTC):** 2026-12-10T15:56:26.223423+00:00
- **k6 first iteration (UTC):** 2026-12-10T15:51:29.988000+00:00
- **k6 last iteration (UTC):** 2026-12-10T15:55:29.427000+00:00
- **k6 start delay (seconds):** 3.880811

## Configured workload

- Executor: `ramping-arrival-rate`
- Start rate: 2 RPS
- Stage targets (configured, not measured): 60s -> 5 RPS, 60s -> 10 RPS, 60s -> 15 RPS, 60s -> 20 RPS
- k6 script: `load-tests/k6/m5-ramp-up.js`
- Target URL: `http://host.docker.internal:8080/api/test`
- VUs: 10 preallocated, 40 maximum
- Collector command: `experiments/scripts/collect-metrics-m5.py --workload ramp-up --run-id 20261210T155121Z`
- Collector Docker command: `docker run --rm -v <repo>:/workspace -w /workspace python:3.12-slim python experiments/scripts/collect-metrics-m5.py --workload <workload> --run-id <run-id>`
- k6 invocation (executable and argument vector): `["C:\\Users\\ajita\\AppData\\Local\\Programs\\DockerDesktop\\resources\\bin\\docker.exe", "run", "--rm", "--pull=never", "-v", "D:\\Mtech-project\\load-tests\\k6:/scripts:ro", "-v", "D:\\Mtech-project\\experiments\\results:/results", "-e", "BASE_URL=http://host.docker.internal:8080", "sha256:70af91f86cd8e142e0544a4edaf79835a80033f71974b92edd5ac36fd4442a7b", "run", "--summary-export=/results/.ramp-up-20261210T155121Z-64a93a6754c5453b901ecb9376d6c375-k6.json", "/scripts/m5-ramp-up.js"]`
- k6 process started / finished: 2026-12-10T15:51:27.0907210+00:00 / 2026-12-10T15:55:33.9260693+00:00
- k6 exit code: 0

## Measured outcomes

| Source/measurement | Result |
|---|---:|
| k6 completed HTTP requests | 2459 |
| k6 completed iterations | 2459 |
| k6 dropped iterations | 0 |
| k6 dropped iterations source | omitted counter in successful pinned legacy export |
| k6 HTTP failure rate | 0 |
| k6 HTTP failure count | 0 |
| k6 check passes | 2459 |
| k6 check failures | 0 |
| k6 HTTP latency P95 (ms) | 7.350509299999998 |
| Prometheus API rate summary | {'count': 59, 'min': 0.018188432157148056, 'median': 7.9113924050632916, 'max': 17.493453593249928, 'mean': 8.263782323255755} |
| Prometheus service-wide rate summary | {'count': 57, 'min': 0.30920334667151694, 'median': 8.60265900369205, 'max': 17.766220541169627, 'mean': 8.696029624816022} |
| Prometheus API HTTP failures per second | {'count': 58, 'min': 0.0, 'median': 0.0, 'max': 0.0, 'mean': 0.0} |
| Prometheus API p95 latency (ms) | {'count': 60, 'min': 0.9500000000000001, 'median': 0.9699487433862434, 'max': 50.05202575, 'mean': 4.14138936235527} |
| Prometheus service-wide p95 latency (ms) | {'count': 59, 'min': 0.972093023255814, 'median': 1.1931522499999991, 'max': 115.20354914999999, 'mean': 7.873058509962422} |

Configured arrival rates are targets, not observed throughput. Prometheus rates use a rolling one-minute window sampled every five seconds; they are not exact five-second request counts.

## Collection diagnostics

- Missing cells by metric: `{"request_rate_rps": 3, "api_request_rate_rps": 1, "api_http_failures_rps": 2, "api_p95_latency_ms": 0, "request_p95_latency_ms": 1, "total_requests": 0, "jvm_memory_mb": 0, "process_cpu_usage": 1, "system_cpu_usage": 0}`
- HTTP preflight endpoints: `{"api": "http://host.docker.internal:8080/api/test", "prometheus_readiness": "http://host.docker.internal:9090/-/ready", "actuator": "http://host.docker.internal:8080/actuator/prometheus"}`
- Verified labels: `{"counter_metric": "http_server_requests_seconds_count", "counter_labels_verified": ["job", "uri", "status"], "api_uri": "/api/test", "observed_status_values": ["200"], "histogram_metric": "http_server_requests_seconds_bucket", "histogram_labels_verified": ["job", "uri", "le"]}`
- Interruptions: `[]`
- Query warnings: 8 (see validation JSON for timestamps and messages)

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

- Collector recorded 8 Prometheus query warning(s).
- One or more metric cells are missing; blank CSV values remain missing and were not replaced with zero.

## Limitations

- One local service instance and one run do not establish production capacity or generalization.
- Prometheus rates are rolling estimates and scrape/query times are not perfectly synchronized.
- No predictive autoscaling claim is made by this experiment.
