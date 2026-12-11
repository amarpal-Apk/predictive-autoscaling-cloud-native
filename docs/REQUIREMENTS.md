# Final architecture requirements

These requirements govern future delivery. See [project status](PROJECT_STATUS.md) for the current implementation and [resource budget](RESOURCE_BUDGET.md) for mandatory limits.

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| R1 | One stateless Spring Boot `order-service` exposing `GET /api/hello` with exact body `Hello World!`, Actuator health, and Micrometer Prometheus metrics. | HTTP 200 and exact response in Compose and through K3s Service, with passing probes, counters and histogram. The target dependency graph and image have no database, JPA, Hibernate or JDBC. |
| R2 | Standalone development via Docker Compose and final deployment via single-node K3s, with a Kubernetes Service balancing one or two ready app pods. | Both modes independently pass smoke checks. Final deployment has no app persistent volume and reaches both replicas through the Service during a controlled trial. |
| R3 | Prometheus collects per-pod metrics. Grafana is optional and uses its built-in storage when enabled. | Replica metrics remain attributable after scaling. Dashboard and autoscaling operate with Grafana disabled. |
| R4 | Linear Regression forecasts workload. Persistence and Moving Average provide baselines. | Replay records the target, observation time, horizon, coverage, and leakage-safe holdouts. Report MAE, RMSE and R² for all three models. Derive the final horizon from measured time to serve and sampling/control delays. |
| R5 | One lightweight Python app provides inference, predictive scaling using the Kubernetes API and a custom HTML dashboard. HPA provides reactive comparison using Metrics Server. | Dashboard shows observed and forecast demand, telemetry freshness, active policy, desired and ready replicas, and recent decisions. Fixed, HPA and predictive modes use zero or one replica writer at any time. |
| R6 | Temporary k6 generates comparable traffic. GitHub Actions handles remote builds, tests, and experiments. | Reproduce a run from pinned tools, manifests and inputs. Archive real exit codes, raw metrics and results. Clean up load generation after each run. |
| R7 | The Intel i5-8265U, 8 GB Windows 11/WSL2 laptop sustains a stable 15-minute demo. | Rehearsal meets [resource and stability gates](RESOURCE_BUDGET.md), including the two-replica case and Grafana-off operation. Do heavy work remotely and keep Compose and K3s mutually exclusive during the demo. |

## Scope exclusions

The target excludes PostgreSQL and other application databases, JPA, Hibernate, JDBC, NGINX and unnecessary ingress controllers, Kafka, Redis, Elasticsearch, TensorFlow, PyTorch, Random Forest, LSTM, Streamlit, React, Angular, Node.js, extra business services, separate frontend containers, service mesh, Helm, unnecessary operators, and paid infrastructure. Grafana can use its built-in storage. Preserve historical code and evidence through Git history and the existing experiment artifacts.

Claims of predictive benefit require matched policy comparisons and actual evidence. The demonstration may show control mechanics and a negative research result if that is what the measurements support.
