# Milestone 5 repeated-burst experiment

- **Run ID:** `20261210T160256Z`
- **Validation:** `passed_with_warnings`
- **Dataset:** `experiments/datasets/repeated-burst-20261210T160256Z-traffic.csv`
- **Configured active duration:** 320 seconds
- **Collector duration:** 380 seconds
- **Sample interval:** 5 seconds
- **Samples collected:** 76 of 76 expected
- **Estimated missing interior sample slots:** 0
- **Observed dataset span:** 374.922266 seconds
- **Collector started (UTC):** 2026-12-10T16:02:58.780323+00:00
- **Collector finished (UTC):** 2026-12-10T16:09:18.751625+00:00
- **k6 first iteration (UTC):** 2026-12-10T16:03:01.037000+00:00
- **k6 last iteration (UTC):** 2026-12-10T16:08:20.332000+00:00
- **k6 start delay (seconds):** 2.256677

## Configured workload

- Executor: `ramping-arrival-rate`
- Start rate: 3 RPS
- Stage targets (configured, not measured): 30s -> 3 RPS, 5s -> 20 RPS, 10s -> 20 RPS, 5s -> 3 RPS, 30s -> 3 RPS, 30s -> 3 RPS, 5s -> 20 RPS, 10s -> 20 RPS, 5s -> 3 RPS, 30s -> 3 RPS, 30s -> 3 RPS, 5s -> 20 RPS, 10s -> 20 RPS, 5s -> 3 RPS, 30s -> 3 RPS, 30s -> 3 RPS, 5s -> 20 RPS, 10s -> 20 RPS, 5s -> 3 RPS, 30s -> 3 RPS
- k6 script: `load-tests/k6/m5-repeated-burst.js`
- Target URL: `http://host.docker.internal:8080/api/test`
- VUs: 10 preallocated, 40 maximum
- Collector command: `experiments/scripts/collect-metrics-m5.py --workload repeated-burst --run-id 20261210T160256Z`
- Collector Docker command: `docker run --rm -v <repo>:/workspace -w /workspace python:3.12-slim python experiments/scripts/collect-metrics-m5.py --workload <workload> --run-id <run-id>`
- k6 invocation (executable and argument vector): `["C:\\Users\\ajita\\AppData\\Local\\Programs\\DockerDesktop\\resources\\bin\\docker.exe", "run", "--rm", "--pull=never", "-v", "D:\\Mtech-project\\load-tests\\k6:/scripts:ro", "-v", "D:\\Mtech-project\\experiments\\results:/results", "-e", "BASE_URL=http://host.docker.internal:8080", "sha256:70af91f86cd8e142e0544a4edaf79835a80033f71974b92edd5ac36fd4442a7b", "run", "--summary-export=/results/.repeated-burst-20261210T160256Z-441e6e13cbb74ea1817d697435b8726f-k6.json", "/scripts/m5-repeated-burst.js"]`
- k6 process started / finished: 2026-12-10T16:02:59.0740487+00:00 / 2026-12-10T16:08:22.4122775+00:00
- k6 exit code: 0

## Measured outcomes

| Source/measurement | Result |
|---|---:|
| k6 completed HTTP requests | 1979 |
| k6 completed iterations | 1979 |
| k6 dropped iterations | 0 |
| k6 dropped iterations source | omitted counter in successful pinned legacy export |
| k6 HTTP failure rate | 0 |
| k6 HTTP failure count | 0 |
| k6 check passes | 1979 |
| k6 check failures | 0 |
| k6 HTTP latency P95 (ms) | 7.2364869999999994 |
| Prometheus API rate summary | {'count': 76, 'min': 0.0, 'median': 6.50980107781743, 'max': 7.6377523186033836, 'mean': 5.2111711129575475} |
| Prometheus service-wide rate summary | {'count': 76, 'min': 0.27277190813042135, 'median': 6.773527381233254, 'max': 7.910385335782219, 'mean': 5.480582631157163} |
| Prometheus API HTTP failures per second | {'count': 76, 'min': 0.0, 'median': 0.0, 'max': 0.0, 'mean': 0.0} |
| Prometheus API p95 latency (ms) | {'count': 75, 'min': 0.95, 'median': 0.9684466019417475, 'max': 0.9972375690607735, 'mean': 0.9660170628475512} |
| Prometheus service-wide p95 latency (ms) | {'count': 75, 'min': 0.9840095465393794, 'median': 1.1609233214285715, 'max': 51.72974725, 'mean': 3.6698404461615346} |

Configured arrival rates are targets, not observed throughput. Prometheus rates use a rolling one-minute window sampled every five seconds; they are not exact five-second request counts.

## Collection diagnostics

- Missing cells by metric: `{"request_rate_rps": 0, "api_request_rate_rps": 0, "api_http_failures_rps": 0, "api_p95_latency_ms": 1, "request_p95_latency_ms": 1, "total_requests": 0, "jvm_memory_mb": 0, "process_cpu_usage": 0, "system_cpu_usage": 0}`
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

## Limitations

- One local service instance and one run do not establish production capacity or generalization.
- Prometheus rates are rolling estimates and scrape/query times are not perfectly synchronized.
- No predictive autoscaling claim is made by this experiment.
