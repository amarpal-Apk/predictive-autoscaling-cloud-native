# Predictive Autoscaling for Microservices

The dashboard is served from the existing prediction application. It uses native HTML, CSS, JavaScript and SVG. It reads the Python status API directly and works independently of Grafana. See the [optional Grafana guide](GRAFANA_MONITORING.md) for technical monitoring and historical queries.

## Open the dashboard

Deploy the [lightweight Kubernetes stack](../infrastructure/kubernetes/lightweight/README.md), then forward the predictor Service to localhost.

```bash
kubectl -n predictive-autoscaling port-forward svc/prediction-service 8090:8090
```

Open `http://127.0.0.1:8090/dashboard`. The Compose predictor also serves this route. Kubernetes pod and replica data require the in-cluster ServiceAccount and appear unavailable in Compose.

Start the [in-cluster hello workload](../infrastructure/kubernetes/lightweight/README.md#service-load-and-replica-bounds) to populate observations. The predictor needs six consecutive five-second observations before publishing a forecast. Use the [mode switch](REACTIVE_HPA.md) to select FIXED, REACTIVE or PREDICTIVE. A predictive run on the demo laptop requires local calibration.

## Read the display

- Current request rate, P95 latency, aggregate JVM process CPU, and JVM memory come from Prometheus. CPU is shown as a percentage of a single CPU core across reporting JVMs. It uses a different denominator from the HPA’s per-pod utilization relative to CPU requests. The health strip reports the prediction application’s health, while the Order Service section reports pod readiness.
- The workload chart plots actual samples at their observation times and predictions at their target forecast timestamps. The dotted vertical line marks the current time. Both charts support two-, five-, and ten-minute windows. The browser retains at most 150 points per series, discards old samples, and leaves gaps where data is missing. A reload starts a new chart history.
- Replica counts come from the controller’s Kubernetes observation. Pod cards show actual pods as running and ready, starting and waiting for readiness, or unavailable because of conditions such as scheduling errors, container startup failures, or termination. A dash indicates unavailable telemetry. A measured zero is shown as zero.
- The scaling history shows the latest in-memory predictor decisions and HPA scale observations. HPA observations use Kubernetes’ last scale timestamp and may lack a known previous replica count. The dashboard updates every five seconds and clears live tiles if it loses its connection to the prediction application.

## Verification

The dashboard’s hosted Kind check opens Chromium under the 20 RPS in-cluster k6 workload and observes a Kubernetes rollout from one to two replicas and back to one. The CPU HPA calibration runs independently. It records desktop and 390 px screenshots, forecast timestamp alignment, pod transitions, browser errors, and disconnect recovery in the workflow artifacts. The target WSL2/K3s demo should be rehearsed separately on the intended laptop.
