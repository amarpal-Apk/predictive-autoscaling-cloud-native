# Project architecture

The existing Spring Boot Order Service keeps order creation, lookup, listing, entities and Spring Data repositories backed by PostgreSQL. The new `GET /api/hello` is a cheap path in the same service. Keep `/api/test` and the previous collectors usable for historical reproduction.

```mermaid
flowchart LR
    K[k6 hello traffic] --> S[Kubernetes Service]
    S --> O[Order Service 1 to 2 replicas]
    O --> D[(PostgreSQL in full mode)]
    O --> P[Prometheus]
    P --> G[Grafana technical monitoring]
    P --> C[Python predictor and controller]
    C --> U[Native HTML dashboard]
    M[Metrics Server] --> H[Reactive HPA]
    H -. reactive mode .-> A[Order Service scale subresource]
    C -. predictive mode .-> A
    A --> O
```

**Full mode** remains the default. Keep the existing Compose database and volume, datasource, repositories, and Actuator database readiness behavior. Hello traffic exercises HTTP and metrics without querying the database.

**Lightweight demo mode** is an explicit Spring profile. It excludes datasource and JPA auto-configuration and gates the database-dependent beans. The same service image serves hello, the lightweight test route and Actuator without PostgreSQL. Full mode and its business routes continue to use the normal PostgreSQL configuration. A K3s demo namespace uses the database-free profile and only Order Service participates in scaling. The documented cleanup targets the demo resources and preserves PostgreSQL resources and persistent data.

**Telemetry and dashboards.** Retain the existing Compose Prometheus configuration and add K3s per-pod discovery separately. Preserve route and pod identity and aggregate counter rates and histogram buckets across replicas. Grafana serves technical monitoring. Provide the project dashboard as native HTML/CSS/JavaScript served by the Python runtime from read-only state endpoints. The dashboard works independently of Grafana and requires no frontend container or Node.js toolchain.

**Control.** Use a ClusterIP Service on single-node K3s and a namespace-scoped Python service account limited to Order Service scaling. HPA owns the reactive mode and uses Metrics Server. Python owns predictive mode only after HPA is inactive. In fixed and dry-run modes Python makes no scale writes. On stale telemetry or failed actions, retain the safe current replica count, record why and reconcile observed state. Compare policies against the same workload and frozen settings.

The operational entry points are the [laptop runbook](DEMO_GUIDE.md) and the [release validation record](FINAL_INTEGRATION.md). Hosted Kind exercises the same Service, controller and dashboards on a disposable Linux node. Windows networking and WSL2 resource pressure are verified on the target laptop.

The predictor and predictive controller share the existing Python process. The gateway, catalog and standalone controller directories retain historical placeholders. The architecture has one business service and one predictive application.
