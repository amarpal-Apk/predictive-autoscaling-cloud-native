# Final integration and demonstration readiness

**Local live readiness is unverified.** The available execution environment is Linux with disposable GitHub-hosted Kind clusters. The target is the Windows 11 Intel Core i5-8265U laptop with 8 GB RAM, WSL2 and a single K3s node. Apply the [laptop startup, preflight and timed sequence](DEMO_GUIDE.md) and save the local gate results before declaring the project demo-ready. Use the [recorded fallback](DEMO_GUIDE.md#recorded-results-fallback) if the laptop cannot complete the rehearsal.

## Preservation audit

Release preparation started from `main` at `77be98d`. The Order Service source, Java build and image inputs, Python runtime/model inputs, PostgreSQL configuration, k6 scenarios, historical datasets and new research files match that baseline. Demo commands use the existing database-free Spring profile and the Kubernetes Service. They leave PostgreSQL resources, secrets and volumes intact.

| Check | Release evidence |
| --- | --- |
| Java business APIs and PostgreSQL | The source retains order creation, lookup, listing and validation and the full-mode datasource/repositories. The hosted integration exercises PostgreSQL-backed create, fetch, list, validation and readiness separately from demo traffic. |
| Exact Hello World endpoint | `GET /api/hello` returns `Hello World!`. Code and the existing smoke load verify the exact body. |
| Historical and current data | Existing datasets and reports remain in `experiments/`. The [current matched trials](../experiments/evaluation/20261212T094046Z-48958992647/) include CSVs, k6 summaries, graphs and receipts. |
| Control and dashboards | The hosted workflows use k6 → Service → Order Service → Prometheus → Linear Regression → Python controller → scale subresource. The integration suites check HPA, FIXED, exclusivity, the native HTML dashboard, and optional provisioned Grafana. |
| Build and image provenance | The [checksum-verified commit-tagged archives](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48958992647/artifacts/16610645567) supply prebuilt application images. The release leaves both image build contexts unchanged. Use the artifact while available or rebuild remotely. |

## Academic conclusions

The matched study completed 24 trials and 225,750 scored requests, with zero failed requests and dropped iterations. Predictive, reactive and fixed modes recorded four, ten and zero 250 ms SLA violations, respectively. Predictive used 23% fewer configured replica-seconds than HPA overall, but used more CPU on all three dynamic profiles. First predictive scale-ups used the observed-rate guard after demand crossed the verified reference. The model reduced pooled RMSE against persistence but underperformed persistence on ramp-up. See the [matched study](EXPERIMENT_RESULTS.md) and [live forecast evaluation](research/LIVE_MODEL_EVALUATION.md).

## Local completion gate

| Requirement | What still requires the laptop |
| --- | --- |
| Environment | Confirm WSL2/systemd/cgroup v2, Windows and WSL RAM/disk pressure, the single Ready K3s node, Metrics API, images, healthy pods and browser localhost forwarding. |
| Capacity and stability | Requalify the selected candidate with the frozen cgroup/JVM/Tomcat baseline. Run and review continuous 30-minute evidence with repeated controller writes and ready-pod cycles, no unexpected restarts or OOM, and the documented latency/error/drop checks. |
| Dashboard and demonstration | Confirm live freshness and responsiveness during scaling. Rehearse the 15-minute sequence, including FIXED, HPA inspection or locally rehearsed HPA transition, and predictive scale-up and scale-down. Toggle Grafana only if planned. |
