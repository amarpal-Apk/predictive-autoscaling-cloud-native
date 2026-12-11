# Resource budget

Target laptop is Intel Core i5-8265U, 8 GB RAM, Windows 11 with WSL2. Plan for a stable 15-minute live demonstration. Use single-node K3s for the final demo and Docker Compose for standalone development, and never run both stacks during the demo. Compile, train and run extensive experiments remotely.

## Initial settings

| Component | Budgeted count | CPU request | CPU limit per instance | Memory request | Memory limit per instance | Ephemeral storage request / limit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Order Service | 1–2 | 50m | 250m | 128Mi | 256Mi | 64Mi / 256Mi |
| Prometheus | 1 | Calibrate | 250m | Calibrate | 256Mi | Calibrate with bounded retention |
| Python predictor, controller and dashboard | 1 | Calibrate | 200m | Calibrate | 128Mi | Calibrate with bounded logs |
| Grafana | 0–1 | Calibrate | 250m | Calibrate | 256Mi | Calibrate with built-in storage |
| Metrics Server | 1 | Calibrate | 100m | Calibrate | 128Mi | Calibrate |
| k6 | 0–1 temporary | Calibrate | 250m | Calibrate | 128Mi | Calibrate with remote artifact export |

Order Service has no persistent volume. Set `-Xms32m -Xmx128m -XX:+UseSerialGC` and Tomcat maximum threads 10, minimum spare threads 2. The container limit covers native JVM memory and threads in addition to the heap. Keep pod count within 1–2 in all demo modes. Count any rollout surge or temporary duplication during planning. Complete rollouts before live trials.

| Two-replica case | Memory limits | CPU limits |
| --- | ---: | ---: |
| Core stack including Metrics Server | 1,024Mi | 1,050m |
| Core plus temporary k6 | 1,152Mi | 1,300m |
| Core plus k6 and optional Grafana | 1,408Mi | 1,550m |

The largest planned steady combination is 1,408Mi, leaving 640Mi against the 2Gi application limit ceiling. The arithmetic includes Metrics Server and excludes all other Kubernetes control-plane, Windows and WSL overhead. It does not estimate actual usage or guarantee node capacity. The core totals assume one instance of each support component. All limits are starting settings subject to measurement. Keep the target below 2Gi after validation and record any proposed revisions.

## Validation and fallback

1. On the actual laptop, record K3s and WSL versions, host memory and swap behavior, node allocatable resources, and baseline use with the cluster idle. Inventory rendered containers, requests and limits, including any K3s-packaged Metrics Server. Use the existing install or replace it deliberately and avoid duplicate instances.
2. Run a Grafana-off 15-minute rehearsal with the prepared images, single and dual app replicas, and a temporary bounded k6 run. Record pod CPU/memory, restart and OOM counts, readiness, proxy-free service availability, ephemeral disk use, and the host/WSL memory trend. Include policy changes and data freshness in the rehearsal log.
3. Pass the rehearsal only if required pods stay available through intended transitions, there are no OOM kills, unexpected restarts, sustained node pressure or load-generator failures, and scale changes remain within bounds. Verify k6 cleanup, metrics continuity and browser usability. Record any missed application SLOs as observed.
4. Keep Grafana off by default if memory is tight. Stop k6 after each load window and remove nonessential jobs. If the laptop still shows pressure, use the fixed one-replica and explicitly labeled replay portions of the rehearsal while diagnosing capacity. That fallback does not satisfy validation of a two-replica live demo.
