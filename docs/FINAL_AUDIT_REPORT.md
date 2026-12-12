# Final audit closure

Baseline `main` was `5dc09015f219b0fe46bac9a851c450ee2566ceeb`. This closure updates operational guardrails and documentation. The model, scientific parameters, resource envelope and archived results are unchanged. See [defect disposition](DEFECT_RESOLUTION_REPORT.md) and [release validation](FINAL_INTEGRATION.md).

## Frozen Order Service settings

| Setting | Checked-in value | Runtime evidence |
| --- | --- | --- |
| CPU request and limit | 50m / 200m | The hosted cgroup receipt records a quota of 20,000 μs per 100,000 μs. The request is configured in the pod specification. |
| Memory request and limit | 128 MiB / 256 MiB | The hosted cgroup receipt records a 268,435,456-byte ceiling. The request is configured in the pod specification. |
| Ephemeral storage request and limit | 64 MiB / 256 MiB | Verified in the pod specification. This closure did not exercise storage eviction or measure effective host capacity. |
| JVM heap, GC and processors | `-Xms32m -Xmx96m -XX:+UseSerialGC -XX:ActiveProcessorCount=1` | The archived process command line shows the four flags. |
| Tomcat threads | 10 maximum, 2 minimum spare | Verified in application configuration. This closure did not sample the running thread pool. |

[Deployment](../infrastructure/kubernetes/lightweight/order.yaml) · [Image entry point](../services/order-service/Dockerfile) · [Tomcat settings](../services/order-service/src/main/resources/application.yaml) · [Hosted runtime receipt](../experiments/rehearsals/20261212T103047Z-48963541216/integration/calibration-runtime.txt)

## Experimental settings and results

| Setting | Provenance and interpretation |
| --- | --- |
| 70 RPS | Conservative remote single-replica reference. The extended Kind calibration confirmed 100 RPS and separately passed its 70 RPS headroom stage. The matched study requalified 70 RPS in all eight blocks. |
| 60 RPS | Lower fallback candidate in the integration and demo qualification tools. A local operator must measure it on the intended node and image before using it. The project has no recorded laptop qualification at either rate. |
| 250 ms | The matched study marks completed requests above 250 ms or failed completions as SLA violations and counts drops separately. The release qualification and soak use a **P95** gate at the same numerical threshold. Earlier capacity screening used tighter thresholds under its own protocol. |
| 30 seconds | The trained model and runtime forecast 30 seconds ahead. Grafana's PromQL `offset 30s` reads the sample issued 30 seconds earlier, placing it at its target time on the comparison chart. |

[Calibration](CAPACITY_CALIBRATION.md) · [Experiment method and results](EXPERIMENT_RESULTS.md) · [Model runtime](../ml/forecast_runtime.py) · [Grafana query](../infrastructure/kubernetes/lightweight/optional/grafana.yaml)

The first live scale-ups used the current-rate guard. A separate fixture replay recorded a forecast-driven scale write through the real Kubernetes API. Advance scaling from live forecasts remains unproven. During the hosted soak, added pods took 53–62 seconds to become Ready, longer than the 30-second forecast horizon. The matched study found 23% fewer configured replica-seconds than reactive HPA in aggregate. Predictive CPU usage was higher on the three dynamic workloads. These are observed trade-offs for the tested workload and runtime. [Fixture evidence](../experiments/rehearsals/20261212T103047Z-48963541216/integration/forecast-replay.json) · [Soak review](../experiments/rehearsals/20261212T103309Z-48963509135-1/review.json)

## Security review

- The predictor has a namespace-scoped read Role. Its optional write permission names only the Order Service scale subresource. The operational mode switch verifies the measured node/image receipt and actual CPU/memory caps before enabling its writer and removes competing HPA ownership. The receipt is an operator-controlled input. Cluster administrators retain direct authority to change RBAC and the Deployment. [Read Role](../infrastructure/kubernetes/lightweight/base/prediction-rbac.yaml) · [Write Role](../infrastructure/kubernetes/lightweight/optional/predictive-write.yaml)
- Compose binds Order Service and PostgreSQL to loopback and takes the PostgreSQL password from the operator environment. The optional Kubernetes database takes a Secret. The older isolated testbed and ephemeral CI smoke still use disposable fixture credentials. Shared deployments need managed secrets and application authentication.
- Grafana anonymous Viewer is a deliberate demo setting on a ClusterIP Service with documented loopback port-forwarding. A shared deployment needs authentication and restricted network access. The bundled Metrics Server TLS exceptions apply to disposable Kind only. The K3s instructions use the packaged Metrics Server. [Grafana](GRAFANA_MONITORING.md) · [Kind manifest](../infrastructure/kubernetes/lightweight/kind/metrics-server.yaml)
- The active build workflow distributes downloadable prebuilt images. The older Remote CI/GHCR workflow is manually disabled. Artifact hosting has a retention window, and operators can rebuild the exact ref on demand through the active workflow. [Remote execution](REMOTE_EXECUTION.md)

### Dependency advisory screen

The repository has no checked-in dependency or image scanning workflow. GitHub's Dependabot Alerts API returned HTTP 403 with the explicit message that alerts are disabled. The on-demand advisory screen below provides point-in-time evidence.

On 2026-12-12, from Codex Cloud, the audit queried GitHub Global Security Advisories against exact Maven versions in the Order Service application JAR built from the audited main. The inventory used embedded Maven metadata and byte-for-byte matches to the Maven cache where metadata was absent. It screened 71 of 72 nested JARs, matched 55 distinct reviewed advisories, including **2 critical and 20 high**, and left Spring Boot's jarmode tooling JAR unmapped. The critical matches were on Spring Web MVC 6.2.7 and concern SSE fragment rendering and XSLT views. The project routes inspected are REST/Actuator. Runtime reachability for these findings was not assessed. Image OS packages, supporting container images, and Python training dependencies were outside this scan. No dependency versions were changed.

[Screen results](../experiments/audits/20261212-maven-advisories.json) · [CVE-2026-47890](https://github.com/advisories/GHSA-j9f9-w8pj-32f8) · [CVE-2026-47884](https://github.com/advisories/GHSA-pc63-qcmh-9cmg)

The advisory matches remain open security work. Plan a supported dependency update and regression check before shared or production deployment. Target Windows/WSL2 readiness also stays open pending capacity qualification, the 30-minute test and the timed 15-minute walkthrough. [Demo guide](DEMO_GUIDE.md)

## Closure checks

The closure passed 11 Java tests, 23 predictor/controller tests and 13 training tests. Both Compose variants rendered with loopback host bindings. All four k6 scripts returned exit 0 on a healthy route and exit 99 on an HTTP failure when running an explicit strict smoke scenario. A mocked kubectl check rejected the former number-and-label invocation and a mismatched node receipt before mutation. The matching receipt reached the transition lock. The matched study and 30-minute stability experiments were not rerun.

Hosted dashboard and regression checks passed at the closure revision, and the regression job produced the checksummed image archive. The reactive job stopped at the warm-up assertion with two ready replicas, before reaching the new receipt path. Its retry stopped during the image build when Maven Central returned HTTP 429. The full handoff order passed a mocked check. A new end-to-end reactive receipt validation remains open. [Hosted integration run](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48995852956) · [Checksummed images](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48995852956/artifacts/16627040536)
