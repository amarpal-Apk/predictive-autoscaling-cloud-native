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

## Open verification and security work

- Target laptop qualification, 30-minute stability and 15-minute live rehearsal have no recorded result.
- Maven version matches include critical/high advisories. Remediation and reachability verification remain open. The scan excludes OS and supporting-image packages. See the [security review](FINAL_AUDIT_REPORT.md#security-review).
