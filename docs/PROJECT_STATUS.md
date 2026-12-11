# Project status

## Hello endpoint and demo profile

This milestone starts from GitHub `main` at `0348ef8`. See the [previous project audit](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/pull/3) and [offline forecasting work](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/pull/1) for the separately reviewed milestones. The existing local baseline edits were preserved in the original checkout.

- `GET /api/hello` returns HTTP 200 and the exact plain text `Hello World!` in both profiles. It shares the existing application and requires no database access. The existing `/api/test` route remains available.
- The default profile retains PostgreSQL-backed order creation, retrieval and listing. Actuator readiness includes the database. The opt-in `demo` profile excludes datasource, JPA and repository startup, omits the database-dependent order routes and retains the lightweight routes, readiness and Micrometer export.
- Both Compose files declare a 0.20 CPU limit, 256 MiB memory limit and 128 MiB memory reservation. The Kubernetes testbed declares 50m CPU and 128 MiB memory requests, 200m CPU and 256 MiB memory limits, and 64/256 MiB ephemeral storage request/limit. Both Docker modes use the requested JVM flags and Tomcat defaults of 10 maximum and 2 minimum spare threads.

## Verified in Cloud

| Check | Result |
| --- | --- |
| Java tests | Maven clean package passed 11 tests with 0 failures, errors or skips, including the 10 existing tests and a real HTTP demo-profile test. |
| Image and startup | The updated multi-stage Docker image built. The two isolated Compose stacks both started and reported healthy. Demo mode started without PostgreSQL. Live full-mode checks passed create (201), lookup and list (200), invalid quantity (400) and an unknown order ID (404) against PostgreSQL. |
| Actuator and Prometheus | Both modes reported UP on health, readiness and liveness. Both exported hello HTTP request counters and duration histogram buckets, JVM memory and process CPU metrics. A separate Prometheus process scraped the demo target and returned its hello counter and histogram samples. |
| Resource evidence | Docker recorded 200,000,000 nanoCPUs, 268,435,456 memory bytes and 134,217,728 reserved memory bytes for each app. The runner uses rootless Docker with cgroup driver `none`. In-container cgroup values were 4 CPUs and 32 GiB, so the declared per-container limits were not enforced. Observed JVM RSS snapshots were approximately 146 MiB in demo and 199 MiB in full mode, with no OOM kill or container restart during the smoke. These snapshots do not establish peak usage, throttling behavior or startup under the enforced limits. |

Use the [Order Service run instructions](../services/order-service/README.md) to repeat the checks. Startup and sustained load under enforced limits still need a cgroup-enabled runner or the target K3s node before freezing the resource baseline. Historical datasets and experiment outputs retain their original conditions.
