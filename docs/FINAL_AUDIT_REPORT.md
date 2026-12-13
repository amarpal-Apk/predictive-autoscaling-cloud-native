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

On 2026-12-12, from Codex Cloud, the audit queried GitHub Global Security Advisories against exact Maven versions in the Order Service application JAR built from the audited main. The inventory used embedded Maven metadata and byte-for-byte matches to the Maven cache where metadata was absent. It screened 71 of 72 nested JARs, matched 55 distinct reviewed advisories, including **2 critical and 20 high**, and left Spring Boot's jarmode tooling JAR unmapped. The critical matches were on Spring Web MVC 6.2.7 and concern SSE fragment rendering and XSLT views. The project routes inspected are REST/Actuator. Runtime reachability for these findings was not assessed. Image OS packages, supporting container images, and Python training dependencies were outside this scan. The baseline archive remains intact. A separate compatible update and rescan are detailed below.

[Screen results](../experiments/audits/20261212-maven-advisories.json) · [CVE-2026-47890](https://github.com/advisories/GHSA-j9f9-w8pj-32f8) · [CVE-2026-47884](https://github.com/advisories/GHSA-pc63-qcmh-9cmg)

The two remaining critical advisories are open release risks. The Spring 6.2 line has no confirmed public fix for them. Confirm a supported backport or qualify a Boot line that manages Framework 7.0.9 or later before shared or production deployment. Target Windows/WSL2 readiness also stays open pending capacity qualification, the 30-minute test and the timed 15-minute walkthrough. [Demo guide](DEMO_GUIDE.md)

## Closure checks

The closure passed 11 Java tests, 23 predictor/controller tests and 13 training tests. Both Compose variants rendered with loopback host bindings. All four k6 scripts returned exit 0 on a healthy route and exit 99 on an HTTP failure when running an explicit strict smoke scenario. A mocked kubectl check rejected the former number-and-label invocation and a mismatched node receipt before mutation. The matching receipt reached the transition lock. The matched study and 30-minute stability experiments were not rerun.

Hosted dashboard and regression checks passed at the closure revision, and the regression job produced the checksummed image archive. The reactive job stopped at the warm-up assertion with two ready replicas, before reaching the new receipt path. Its retry stopped during the image build when Maven Central returned HTTP 429. The full handoff order passed a mocked check. A new end-to-end reactive receipt validation remains open. [Hosted integration run](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48995852956) · [Checksummed images](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48995852956/artifacts/16627040536)

## PR #19 follow-up

### Root causes and corrections

- **HPA warm-up.** On 2026-12-12 at 16:15:41 UTC, Metrics Server reported 34m CPU against the 50m pod request. The HPA reported 68% against its 50% target and emitted `SuccessfulRescale` with reason “cpu resource utilization (percentage of request) above target.” The second pod was initially unready and later became Ready. The final warm-up sample was two Ready replicas at 15m average CPU or 30% of request. Even at that reading, the ratio calculation `ceil(2 × 30 / 50)` recommends two. The controller's scale-down stabilization window is 60 seconds. Five RPS did not guarantee a one-replica steady state on that host. The test now verifies one Ready replica in FIXED, records measured idle CPU before enabling the HPA, preserves the 70 RPS high stage, and verifies both HPA rescale events. Recovery uses a 1 RPS integration-test load to distinguish the scale-down phase. The frozen setup, 50% HPA target and archived experiment scenarios are unchanged. [Original reactive failure](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48995852956/job/150700741056)
- **Maven HTTP 429.** The retry's uncached Docker build received HTTP 429 from Maven Central while fetching `spring-boot-starter-parent:3.5.0`. It ended before compiling or starting Kind. Other jobs resolved the same unchanged POM. The evidence supports a transient download throttle compounded by separate cold builds per matrix suite. CI now builds and packages the Java application once with tests enabled and strict checksum enforcement, caches eligible BuildKit layers in GitHub Actions, and supplies one checksummed archive to every Kind suite. The jobs compare loaded image IDs against the build receipt before deployment. Cold cache misses still depend on Maven Central availability. [Failed retry](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48995852956/job/150706600969)

### Dependency disposition and current tests

See the [22-item dependency triage](DEPENDENCY_ADVISORY_TRIAGE.md) for the baseline versions, each affected range, direct/transitive status, public fixed versions, reachability and recommended remediation. The compatible update selects Boot **3.5.16**, Jackson BOM **2.21.7**, PostgreSQL JDBC **42.7.12**, and embedded Tomcat **10.1.59**. It selects Spring Framework **6.2.19**, which remains affected by both critical Web MVC advisories. The final Cloud rescan matched none of the 20 baseline high IDs and still matched the two critical Web MVC IDs. The scan covers the Maven application JAR. It excludes the operating system and supporting images.

The final patched Cloud package passed 11 Java tests with strict Maven checksums. An isolated running patched JAR passed the PostgreSQL-backed REST/Actuator check, database-free `/api/hello`, readiness, absence of demo order routes, and the Prometheus hello counter check. The frozen resource manifest, JVM flags, Tomcat thread settings and historical datasets are unchanged.

Hosted validation is recorded in the [old-version shared-image run](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48999533856) and [patched shared-image run](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49000050624).

The original-version shared-image regression ran 4,200 requests without failures or drops during its capacity job, but P95 was 50.69 ms against that job's 50 ms gate. The later wait for Job completion timed out because the k6 Job had failed its threshold. The gate was preserved. The dashboard job passed on that bundle. [Original-version regression artifact](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48999533856/artifacts/16628216091)

Both early shared-image reactive runs used an unintended recovery rate. The generator's global replacement for `MIN_REQUESTS` also rewrote the literal `1` just assigned to `OFFERED_RPS`, yielding 247 RPS instead of 1 RPS. The original-version run recorded 61,749 completions, zero failed requests and two drops during that stage. The patched run recorded 61,751 completions, zero failed requests and zero drops, but the stage failed its scale-down assertion. Its preceding 70 RPS stage completed 13,301 requests without failures or drops. The follow-up targets each named environment variable independently. A rendered-manifest check verified `OFFERED_RPS=1`, `MIN_REQUESTS=247` and `DURATION=250s` together. [Corrected hosted run](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159)

The corrected run imported the BuildKit cache and exported the same Order Service image configuration digest as the patched run that executed all 11 Java tests. The exact digest is `sha256:1c6a1987f43bef6d0ac4ed4f26c4866546ad57cfd80d0f2be9bce0a556797aa6`. The script-only correction reused the tested image's layers. Each Kind suite checks the loaded image IDs against its shared build receipt. [Patched build](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49000050624/job/150714345753) · [Cache reuse](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159/job/150930391074)

### Corrected hosted reactive result

The corrected Kind reactive job passed on the validated image. FIXED started with one Ready Order Service replica and zero HPAs. Metrics Server reported Available. REACTIVE had one CPU HPA with a 50% target, a 50m CPU request and 1–2 replica bounds. The predictive service account lacked scale-update permission and the controller reported dry-run with zero applied writes.

| Stage | Offered rate | Completed requests | Failed HTTP requests | Dropped iterations | P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FIXED warm-up | 5 RPS | 301 | 0 | 0 | 52.35 ms |
| REACTIVE load | 70 RPS | 13,300 | 0 | 0 | 39.98 ms |
| REACTIVE recovery | 1 RPS | 251 | 0 | 0 | 0.804 ms |
| FIXED capacity qualification | 70 RPS | 4,201 | 0 | 0 | 0.486 ms |

The HPA increased replicas at 04:33:06 UTC after CPU exceeded target. The first sample with two Ready pods was at 04:33:58 UTC, 52 seconds later. The HPA reduced replicas at 04:37:06 UTC when metrics were below target. The 04:37:11 UTC sample showed one configured and one Ready. Configured and HPA desired replicas stayed within 1–2. The qualification verified 200m CPU and 256 MiB memory cgroup limits and passed the 50 ms P95 limit. Its receipt was bound to the Kind node and tested image. The controller entered live PREDICTIVE with 70 RPS, write permission restored and no HPA. The return through REACTIVE withdrew write access, then FIXED finished with one Ready replica and no HPA. [Reactive job](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159/job/150930586739) · [Reactive evidence](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159/artifacts/16657360116)

Laptop preparation can proceed in an isolated environment. Qualify the patched image on the actual WSL2/K3s laptop before using live predictive mode, then repeat the 30-minute stability run and 15-minute rehearsal. Repeat matched capacity and performance trials before attributing the archived performance measurements to the patched image. The archived measurements and original image IDs remain intact. The two critical Spring MVC findings and local readiness stay open.

All jobs in the corrected hosted run passed: image build, browser dashboard, reactive Kubernetes integration and predictive regression. The regression exercised forecast and metrics collection, scale-subresource denial and recovery, predictive scale-up, stale-metrics hold and eventual scale-down. [Full run](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159) · [Regression evidence](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159/artifacts/16656712828) · [Dashboard evidence](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159/artifacts/16656510931)
