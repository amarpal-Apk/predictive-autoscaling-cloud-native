# Viva quick reference

| Topic | Short answer |
| --- | --- |
| Linear regression | The model uses a short window of recent request rates to forecast demand 30 seconds ahead. Compare it with persistence and moving average. In the hosted evaluation, pooled RMSE was 54.69 RPS versus persistence's 65.16 RPS. On ramp-up, persistence did better at 29.64 RPS versus 64.42 RPS. |
| Kubernetes scaling | The Deployment controls the desired replica count. A pod starts receiving traffic through the Service when it passes readiness. FIXED holds one replica. REACTIVE and PREDICTIVE can use one or two. |
| Reactive HPA | HPA uses observed CPU utilization from Metrics Server to adjust replicas against its target. Prometheus supplies request-rate telemetry for prediction and monitoring. |
| Predictive controller | The controller runs inside the Python prediction service. It uses the larger of current and forecast demand when both are available, compares demand with qualified per-replica capacity, and applies readiness and cooldown checks. The mode switch grants scaling authority to one controller at a time. |
| Metrics | P95 is the latency at or below which roughly 95% of sampled requests completed. Dropped k6 iterations are planned starts that did not occur. Replica-seconds integrate the configured replica count, while CPU measures consumption. |
| Main limitation | The first dynamic predictive scale-ups used the current-rate guard. Hosted pod readiness took longer than the 30-second horizon, leaving advance scale-up unproven. Predictive used 23% fewer configured replica-seconds than reactive HPA in the matched study and more measured CPU on dynamic workloads. |

[Full viva questions](VIVA_QUESTIONS.md) · [Evidence map](EVIDENCE_TO_CLAIM.md)
