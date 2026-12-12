# Project requirements

Preserve the working PostgreSQL-backed Order Service and add a lightweight workload path to it. Use [project status](PROJECT_STATUS.md) for evidence and the [resource budget](RESOURCE_BUDGET.md) for the baseline to validate.

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| R1 | Preserve existing order creation, lookup, listing, validation and database-backed readiness. Retain entities, repositories, business logic, and the default database configuration. | Remote regression tests and a PostgreSQL integration smoke show the existing contracts. |
| R2 | Add `GET /api/hello` returning HTTP 200 and plain text `Hello World!` on the same service. Use this route for new lightweight workload experiments. | Unit and live tests verify the exact body, and route metrics identify `/api/hello`. Existing routes, including `/api/test`, remain available in full mode. |
| R3 | Make PostgreSQL optional only in an explicit lightweight demo mode if feasible. | Show startup and readiness without a database and working hello traffic and metrics in demo mode. Keep normal startup and CRUD with PostgreSQL. If mode separation cannot preserve those guarantees, retain PostgreSQL in the demo and record its resource cost. |
| R4 | Use Spring Boot Actuator and Micrometer with Prometheus collection. Preserve Grafana for technical monitoring and provide an independent native HTML project dashboard. | Verify per-pod counters, latency and readiness after scaling. Show forecast, observed load, active policy, replica state and decision history independently of Grafana. |
| R5 | Deploy on single-node K3s. Scale only Order Service between one and two replicas using Python predictive control. Use lightweight Linear Regression and HPA as the reactive comparison. | Validate Service routing and Metrics Server. Demonstrate mutually exclusive scale writers, bounded actions and safe handling of failed or stale telemetry. Evaluate held-out forecasts and compare matched reactive and predictive runs. |
| R6 | Use GitHub Actions for remote builds, training and experiments. Preserve existing Docker configuration, Prometheus configuration, k6 scripts, CSVs and historical measurements where applicable. | Reproduce from versioned inputs and archived results. Keep new hello profiles and run artifacts separate from historical workloads. |
| R7 | Validate the fixed per-replica baseline and a stable 15-minute demonstration on the target Windows 11/WSL2 laptop. | Record actual JVM flags, Tomcat settings, resource limits, pressure, pod health and observed readiness under load using the frozen experimental baseline. Pass a continuous 30-minute local qualification with repeated 1→2→1 cycles and the timed 15-minute rehearsal. |

| R8 | Rehearse using prebuilt images, recorded capacity and application-only resource accounting. | The release receipt distinguishes hosted validation and the laptop gate. Preserve an explicitly labeled recorded-results fallback and existing PostgreSQL data. |

Keep one business microservice. Exclude Kafka, Redis, NGINX, Elasticsearch, service mesh, heavy ML frameworks, React, Angular, Node.js and separate frontend containers. Do not infer general predictive benefit from a single trace or advertise a demo as validated before rehearsal.
