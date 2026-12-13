# Defect resolution report

| Audit item | Disposition | Change or evidence |
| --- | --- | --- |
| Placeholder paths presented as live services and old audit described as current | **RESOLVED** | Repository layout and architecture identify the historical placeholders. Project status labels the pre-implementation snapshot as historical. The controller location remains in the existing Python predictor. |
| Frozen settings and experimental provenance were easy to conflate with laptop results | **RESOLVED** | The [audit report](FINAL_AUDIT_REPORT.md) distinguishes configuration, hosted runtime measurements and pending laptop verification. All frozen values and published experiment parameters remain intact. |
| Development Compose published database and unauthenticated HTTP interfaces broadly with a default password | **RESOLVED** | Loopback binds and operator-supplied database credentials. The collection workflow generates a disposable password. A persistent database keeps its initialized password. |
| k6 smoke checks could fail without a nonzero process exit | **RESOLVED** | Default runs require successful HTTP checks. Use `STRICT_SMOKE=true` with an explicit scenario override for the same exit behavior. Archived research harnesses continue to collect failure outcomes under their own validity rules. |
| Mode switch accepted an arbitrary capacity number and evidence label | **RESOLVED** | Normal predictive activation requires a qualification receipt for the node and ready Order Service image, plus the demo profile and frozen resource checks. The hosted test and research callers write receipts following qualification. |
| Documented GHCR distribution was disabled | **RESOLVED** for the demo distribution workflow | Run the active Kubernetes workflow on the intended source ref and download its checksummed archive. A durable GHCR endpoint is unavailable, and GitHub Actions artifact expiry still applies. |
| Live early scaling and positive performance benefit | **ACCEPTED RESEARCH** | The live increases used the current-rate guard. Fixture replay verified forecast-origin actuation. The 53–62 s startup exceeds the 30 s model horizon in the hosted soak. The 23% replica-second reduction against HPA is a measured aggregate rather than a general efficiency claim. |
| Demo Grafana access and Kind Metrics Server TLS exceptions | **RESOLVED** as an audit documentation gap | Documented the demo-only exposure and trust boundary. Production authentication, secrets and network controls remain deployment requirements. |
| Reactive warm-up and recovery test sequencing | **RESOLVED** | Hosted Kind captured HPA events for 1→2→1 and zero failed HTTP requests or k6 drops across all 18,053 requests. The node- and image-bound 70 RPS qualification receipt enabled live PREDICTIVE and safe return to FIXED. [Reactive evidence](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159/artifacts/16657360116) |
| Repeated independent builds and Maven Central HTTP 429 | **RESOLVED** for the CI design | Build once with the GHA BuildKit cache and share the checksum- and image-ID-verified bundle. The corrected hosted run reused the tested image. Maven Central can still throttle a cold cache. [Image build](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159/job/150930391074) |

## Open verification and security work

- Target laptop qualification, 30-minute stability and 15-minute live rehearsal have no recorded result.
- The patched Maven application JAR no longer matched the 20 baseline high advisories. The two critical Spring Web MVC advisories remain open. See the [dependency triage](DEPENDENCY_ADVISORY_TRIAGE.md) for reachability, fixes and scan limits.

## Step 20 Spring MVC closure

| Item | Disposition | Evidence |
| --- | --- | --- |
| CVE-2026-47890 and CVE-2026-47884 | **FIXED IN THE BOOT 4 BUILD** | The executable JAR contains Spring MVC 7.0.11, beyond both affected ranges. The prior images remain affected by version. [Current advisory disposition](DEPENDENCY_ADVISORY_TRIAGE.md#step-20-disposition--2026-12-13) |
| Demo isolation | **VERIFIED IN SOURCE AND HOSTED CHECKS** | ClusterIP Services, loopback helper bindings, scoped scaling authority and explicit database secrets remain in place. Grafana uses demo-only anonymous access. |
| Broader hardening and physical rehearsal | **OPEN** | Existing manifests have no enforced restricted Pod Security profile or traffic isolation policy. Laptop capacity, stability and rehearsal require the replacement laptop. No residual risk acceptance has been granted. |
