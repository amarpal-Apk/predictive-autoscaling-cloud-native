# Final lightweight architecture

This is the target for future implementation. The existing database-backed Compose stack and kind testbed are historical baselines. Their results are inventoried in [project status](PROJECT_STATUS.md).

```mermaid
flowchart LR
    K[k6 temporary load] --> S[Kubernetes Service]
    S --> O[Stateless order-service pods]
    O --> P[Prometheus per-pod scrape]
    P --> C[Python forecast and controller]
    B[Browser] --> C
    P --> G[Optional Grafana]
    M[Metrics Server] --> H[Reactive HPA]
    H -. reactive mode .-> D[Order Service deployment scale]
    C -. predictive mode .-> D
    D --> O
```

## Runtime

- Retain the Java 17 Spring Boot service name and instrumentation. The sole business endpoint in the final runtime is `GET /api/hello`, returning exactly `Hello World!`. Use Actuator liveness and readiness without database indicators. Apply the JVM, Tomcat and pod settings in the [resource budget](RESOURCE_BUDGET.md).
- Compose runs one app container for standalone development. Keep the app and any monitoring on the project network. K3s runs the final stack on one WSL2 node. Use plain manifests and a ClusterIP Service, with port-forwarding for the local browser. Disable bundled ingress and external load balancer add-ons that the demo does not use, including Traefik and ServiceLB. Prepare images before the live demo.
- Scrape each ready pod using Kubernetes discovery or EndpointSlices with read-only access. Use consistent `/api/hello` labels. Aggregate reset-aware counter rates and histogram buckets across pod identities. Use bounded retention and ephemeral Prometheus storage. Grafana is an optional deployment with internal storage, and its absence must not affect data collection or control.
- One Python process queries Prometheus, constructs causal features, runs Linear Regression, and serves custom HTML with current signal, forecast, health, ready and desired counts, and decision history. Use a small versioned coefficient and preprocessing artifact where parity with the offline predictor is verified. Keep the runtime free of training and plotting imports. Store a bounded recent decision history and export run evidence remotely.

## Replica ownership

| Mode | Replica writer | Behavior |
| --- | --- | --- |
| Fixed | Operator or experiment setup | Set a fixed replica count, with HPA absent and Python writes disabled. |
| Reactive | HPA | Use CPU utilization from Metrics Server and the declared CPU requests. HPA bounds are 1–2. Python observes and serves the dashboard with writes disabled. |
| Predictive | Python | Ensure HPA is absent before enabling writes. Use a namespace-scoped service account permitted to read the app scale state and patch only its `deployments/scale` subresource. |

When changing modes, disable the outgoing writer and verify its state before starting the incoming writer. Preserve the current count during handoff. Base capacity on measured service throughput and scale lead time. Bound actions to 1–2, add cooldown and sustained headroom before downscaling, and reconcile pending readiness before acting again. On stale or invalid telemetry, hold the current count and record the reason. Rehearse dry-run, active transitions and return to fixed mode. Never present scripted replay as a live prediction.
