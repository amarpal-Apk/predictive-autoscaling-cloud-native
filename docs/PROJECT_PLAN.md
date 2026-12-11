# Baseline and remaining milestones

The existing application and offline research remain valid historical baselines. Steps below are separate follow-up PRs from the latest `main`. This milestone audits and documents the scope.

| Milestone | Remaining work | Exit evidence |
| --- | --- | --- |
| F1 · Extend Order Service | Add hello and tests. Keep the existing business APIs and PostgreSQL defaults. Apply and measure the fixed resource, JVM and Tomcat settings. Test optional database-free startup behind an opt-in demo mode. | Build and run relevant Java tests remotely. Smoke-test CRUD, database readiness, exact hello body and hello metrics. Document whether database-free mode can preserve full mode. |
| F2 · K3s and telemetry | Add separate single-node K3s manifests for the chosen mode, retaining existing Compose, Prometheus and kind assets. Configure the Service, per-pod scrapes, Metrics Server and Grafana. | Validate one and two app replicas, Service routing, usable Metrics API, per-pod collection and Grafana. Confirm supporting workloads are outside the scaling target. |
| F3 · Workload and forecast | Add hello-specific k6 profiles without changing existing scripts. Capture new traces under the fixed settings, recording offered and delivered traffic. Measure startup-to-serving time and capacity. Reuse leakage-safe features and Linear Regression with persistence and moving-average baselines. | Record the measured resource envelope, forecast horizon, coverage and held-out MAE/RMSE/R². Save repeatable artifacts and report negative findings. |
| F4 · Predictive control and dashboard | Add Python inference and Kubernetes scale adapter, native HTML dashboard, and CPU HPA comparison. Implement fixed, dry-run, reactive and predictive modes with single-writer transitions and rollback. | Verify bounds 1–2, stale telemetry, failure handling, safe mode switches and independent dashboard operation. Enable live predictive control after suitability and dry-run checks. |
| F5 · Remote evidence | Add GitHub Actions for remote builds, tests, training and controlled experiments. Compare fixed, HPA and predictive modes under matching conditions. | Archive versioned run inputs, telemetry, test results and tool exit codes, plus latency, errors, drops, ready and desired counts, and replica-seconds. |
| F6 · Live demonstration | Rehearse for 15 minutes on the specified laptop using prebuilt images and the chosen database mode. | Demonstrate stable health, policy changes, Grafana and the project dashboard. Record resource measurements and any fallback used. |

Start with F1. Do not freeze workload comparisons until the baseline settings have passed the [validation gates](RESOURCE_BUDGET.md). See [status](PROJECT_STATUS.md) for completed and partial work.
