# Milestone 5 ramp-up experiment

- **Run ID:** `20261210T151108Z`
- **Validation:** `passed_with_warnings`
- **Dataset:** `experiments/datasets/ramp-up-20261210T151108Z-traffic.csv`
- **Configured active duration:** 240 seconds
- **Collector duration:** 300 seconds
- **Sample interval:** 5 seconds
- **Samples collected:** 60 of 60 expected
- **Estimated missing interior sample slots:** 0
- **Observed dataset span:** 294.962773 seconds
- **Collector started (UTC):** 2026-12-10T15:11:12.057286+00:00
- **Collector finished (UTC):** 2026-12-10T15:16:12.050365+00:00
- **k6 first iteration (UTC):** 2026-12-10T15:11:13.921000+00:00
- **k6 last iteration (UTC):** 2026-12-10T15:15:13.349000+00:00
- **k6 start delay (seconds):** 1.863714

## Configured workload

- Executor: `ramping-arrival-rate`
- Start rate: 2 RPS
- Stage targets (configured, not measured): 60s -> 5 RPS, 60s -> 10 RPS, 60s -> 15 RPS, 60s -> 20 RPS
- k6 script: `load-tests/k6/m5-ramp-up.js`
- Target URL: `http://host.docker.internal:8080/api/test`
- VUs: 10 preallocated, 40 maximum
- Collector command: `experiments/scripts/collect-metrics-m5.py --workload ramp-up --run-id 20261210T151108Z`
- Collector Docker command: `docker run --rm -v <repo>:/workspace -w /workspace python:3.12-slim python experiments/scripts/collect-metrics-m5.py --workload <workload> --run-id <run-id>`
- k6 invocation (executable and argument vector): `["C:\\Users\\ajita\\AppData\\Local\\Programs\\DockerDesktop\\resources\\bin\\docker.exe", "run", "--rm", "--pull=never", "-v", "D:\\Mtech-project\\load-tests\\k6:/scripts:ro", "-v", "D:\\Mtech-project\\experiments\\results:/results", "-e", "BASE_URL=http://host.docker.internal:8080", "sha256:70af91f86cd8e142e0544a4edaf79835a80033f71974b92edd5ac36fd4442a7b", "run", "--summary-export=/results/.ramp-up-20261210T151108Z-3fed3b694452403d973227802420c5c4-k6.json", "/scripts/m5-ramp-up.js"]`
- k6 process started / finished: 2026-12-10T15:11:12.5549303+00:00 / 2026-12-10T15:15:14.6440031+00:00
- k6 exit code: 0

## Measured outcomes

| Source/measurement | Result |
|---|---:|
| k6 completed HTTP requests | 2457 |
| k6 completed iterations | 2457 |
| k6 dropped iterations | 2 |
| k6 dropped iterations source | exported counter |
| k6 HTTP failure rate | 0 |
| k6 HTTP failure count | 0 |
| k6 check passes | 2457 |
| k6 check failures | 0 |
| k6 HTTP latency P95 (ms) | 11.194496999999997 |
| Prometheus API rate summary | {'count': 59, 'min': 0.01818413252595785, 'median': 8.09164469497227, 'max': 17.67497681523103, 'mean': 8.270203820796358} |
| Prometheus service-wide rate summary | {'count': 59, 'min': 0.2909461204153256, 'median': 8.364396763342123, 'max': 17.947738803120398, 'mean': 8.535563137025857} |
| Prometheus API HTTP failures per second | {'count': 60, 'min': 0.0, 'median': 0.0, 'max': 0.0, 'mean': 0.0} |
| Prometheus API p95 latency (ms) | {'count': 60, 'min': 1.6165541249999997, 'median': 3.121137887152778, 'max': 7.340031249999997, 'mean': 3.423489022427456} |
| Prometheus service-wide p95 latency (ms) | {'count': 59, 'min': 1.875478565789471, 'median': 3.9059433999999897, 'max': 70.46430715000002, 'mean': 9.462622643090125} |

Configured arrival rates are targets, not observed throughput. Prometheus rates use a rolling one-minute window sampled every five seconds; they are not exact five-second request counts.

## Collection diagnostics

- Missing cells by metric: `{"request_rate_rps": 1, "api_request_rate_rps": 1, "api_http_failures_rps": 0, "api_p95_latency_ms": 0, "request_p95_latency_ms": 1, "total_requests": 0, "jvm_memory_mb": 0, "process_cpu_usage": 0, "system_cpu_usage": 1}`
- HTTP preflight endpoints: `{"api": "http://host.docker.internal:8080/api/test", "prometheus_readiness": "http://host.docker.internal:9090/-/ready", "actuator": "http://host.docker.internal:8080/actuator/prometheus"}`
- Verified labels: `{"counter_metric": "http_server_requests_seconds_count", "counter_labels_verified": ["job", "uri", "status"], "api_uri": "/api/test", "observed_status_values": ["200"], "histogram_metric": "http_server_requests_seconds_bucket", "histogram_labels_verified": ["job", "uri", "le"]}`
- Interruptions: `[]`
- Query warnings: 4 (see validation JSON for timestamps and messages)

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

- Collector recorded 4 Prometheus query warning(s).
- One or more metric cells are missing; blank CSV values remain missing and were not replaced with zero.
- k6 reported dropped iterations.

## Limitations

- One local service instance and one run do not establish production capacity or generalization.
- Prometheus rates are rolling estimates and scrape/query times are not perfectly synchronized.
- No predictive autoscaling claim is made by this experiment.
