# Grafana technical monitoring

The optional Grafana deployment provisions one dashboard, **Predictive Autoscaling for Microservices**, and one Prometheus data source. The dashboard refreshes every 10 seconds and opens on the last 15 minutes. Use the time picker to inspect earlier samples. The in-cluster Prometheus uses one-hour retention and a 64 MB block budget, so its available history can be shorter. Export experiment data separately when it needs to survive the demo cluster.

## Enable or disable

Deploy the [base Kubernetes stack](../infrastructure/kubernetes/lightweight/README.md) first. To enable Grafana and open the provisioned dashboard, run the following commands from the repository root.

```bash
kubectl apply -f infrastructure/kubernetes/lightweight/optional/grafana.yaml
kubectl -n predictive-autoscaling rollout status deploy/grafana
kubectl -n predictive-autoscaling port-forward svc/grafana 3000:3000
```

Open `http://127.0.0.1:3000/d/predictive-autoscaling`. The Service is ClusterIP and the demo enables anonymous Viewer access. Keep the port-forward on loopback. Grafana uses its embedded SQLite database on a bounded ephemeral volume. The dashboard and data source are provisioned again after Grafana is recreated.

To disable Grafana, stop its port-forward and delete the optional manifest’s resources.

```bash
kubectl delete -f infrastructure/kubernetes/lightweight/optional/grafana.yaml --ignore-not-found
```

Prometheus stores the measurements. The [independent HTML dashboard](DEMO_GUIDE.md) still reads the predictor after Grafana is removed.

## Read the panels

| Panels | Metric source and interpretation |
| --- | --- |
| Current and predicted request rates | Existing predictor gauges for `/api/hello`. The forecast is for 30 seconds ahead. |
| Actual versus predicted workload | The same gauges over time. Grafana applies a 30-second PromQL offset to place the historical forecast at its target time, with Prometheus scrape-time granularity. |
| P95 latency | The predictor’s Prometheus histogram calculation for `/api/hello` across reporting pods. |
| Failed request percentage | HTTP 4xx and 5xx responses divided by measured Order Service requests over a minute. When traffic exists and no failures occurred, the panel shows 0%. Idle or missing telemetry leaves a gap. |
| JVM memory and CPU utilization | Combined reporting JVM memory in MiB and process CPU as a percentage of one CPU core. HPA uses a separate CPU denominator based on pod requests. |
| Current, ready, and desired replicas | Gauges published by the existing Kubernetes observer. In dry-run, desired replicas can be a recommendation. |
| Scaling events | Observed Kubernetes scale-target changes and predictor write/error counters over two minutes. A single scaling action can appear in both the observed and predictor series. |
| Scaling mode and prediction availability | Existing mode and model availability gauges. UNKNOWN indicates an unverified operating mode. |

A gap or **No data** indicates an unavailable series. For example, the forecast is unavailable during initial model warm-up. Predictor-write and API-error series are absent until those event types occur.

## Resources and hosted verification

Grafana starts with a 25m CPU request, 100m CPU limit, 64Mi memory request, and 256Mi memory limit. The hosted Kind dashboard check verifies Grafana’s provisioned dashboard and data source, opens it in Chromium, checks live queries and refreshes during the existing workload and replica transitions, and records cgroup CPU and memory snapshots. Resource measurements on the demo laptop remain part of its local rehearsal.
