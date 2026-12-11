# Resource budget and freeze criteria

Target: Windows 11, WSL2, Intel Core i5-8265U with 4 physical cores and 8 logical processors, and 8 GB RAM. Use prebuilt images and run a stable 15-minute live demo. Keep the Compose and K3s application stacks from running concurrently. Build, train and run extensive experiments remotely.

## Fixed Order Service baseline to validate

| Resource | Request per replica | Limit per replica |
| --- | ---: | ---: |
| CPU | 50m | 200m |
| Memory | 128Mi | 256Mi |
| Ephemeral storage | 64Mi | 256Mi |

Use exactly `-Xms32m -Xmx96m -XX:+UseSerialGC -XX:ActiveProcessorCount=1` and Tomcat maximum threads 10, minimum spare threads 2. The pod budget covers JVM native memory as well as heap. Only Order Service scales, with a minimum of one and maximum of two replicas. Two replicas total 100m/400m CPU, 256Mi/512Mi memory, and 128Mi/512Mi ephemeral storage (requests/limits).

## Provisional supporting limits

| Component | Maximum count in trial | Memory limit per instance | CPU limit per instance |
| --- | ---: | ---: | ---: |
| Prometheus | 1 | 256Mi | 250m |
| Python controller and native HTML dashboard | 1 | 128Mi | 200m |
| Grafana | 1 | 256Mi | 250m |
| Metrics Server | 1 | 128Mi | 100m |
| Temporary k6 | 1 | 128Mi | 250m |
| PostgreSQL when enabled | 1 | 256Mi (current Compose cap) | Set and measure before final experiments |

With two app replicas and all supporting tools listed above, the calculated limits total **1,408Mi and 1,450m CPU** without PostgreSQL. With PostgreSQL at the current 256Mi cap, the memory total is **1,664Mi**. The CPU sum excludes PostgreSQL until its limit has been set. These totals exclude Windows, WSL2 and other Kubernetes overhead. They are a planning envelope, separate from actual usage, pod requests and node allocatable resources.

## Freeze gate

1. Check the rendered K3s settings, app container JVM arguments and Tomcat configuration. Measure one and two replicas at idle and under a fixed hello workload. Check the full-mode startup and CRUD independently.
2. Confirm the selected mode before running comparisons. If demo mode omits PostgreSQL, test startup, readiness, route availability and counters with no database reachable. If the database is retained, measure its CPU, memory, connection demand and storage as a fixed supporting workload.
3. Rehearse for 15 minutes on the specified laptop. Record host and WSL memory pressure, pod CPU/memory, ephemeral storage, dropped traffic, latency, readiness and restart/OOM counts. Check Grafana and the independent dashboard. Remove temporary k6 jobs after load generation.
4. Freeze the settings only after the observed run meets the agreed demo latency/error bounds, keeps replicas within 1–2 and avoids unexpected restarts, OOM kills or sustained pressure. Record any deviations, fallback mode and retrial. A fallback rehearsal without the full demo scope does not establish full validation.

## Hello calibration

Use one demo-profile replica with autoscaling disabled. Verify the container's actual cgroup CPU quota and memory limit before testing. Use [the calibration protocol](CAPACITY_CALIBRATION.md) for thresholds, remote evidence and local rehearsal. Keep the requested resource, JVM and Tomcat settings during calibration. Freeze the baseline for final datasets only after an enforced-limits run confirms stability. Record hardware and runtime differences for any transfer to the laptop.

Hosted Kind verified the exact app limits and 400 RPS for 60 seconds, followed by a passing 280 RPS headroom trial. Freeze the tested JVM, Tomcat and app resource settings for comparable remote `/api/hello` experiments. On the target laptop, freeze the demonstration load only after its own low-load and stability checks.

The extended hosted sweep confirmed 100 RPS for 60 seconds and passed a separate 70 RPS headroom trial with the same frozen settings. Its 100 RPS screen exceeded the predeclared latency headroom guardrail, so higher stages were skipped. Use 70 RPS as the conservative remote planning rate across the two observed hosts. Keep these settings for comparable remote hello datasets. The target laptop still requires its own rehearsal.
