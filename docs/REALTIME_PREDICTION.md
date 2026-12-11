# Real-time workload prediction

The Python service polls Prometheus every five seconds, retains six consecutive observations in a bounded deque, and uses the [trained JSON bundle](../experiments/results/hello-linear-20261211T111143Z/model.json) to forecast offered request rate 30 seconds ahead. It uses the same features and portable arithmetic as [offline evaluation](HELLO_LINEAR_FORECAST.md). The observed input is application throughput and can understate incoming demand when the service saturates.

## Compose development

Add the overlay to either existing Compose project. The demo example avoids PostgreSQL. Use `compose.yaml` as the first file for the normal PostgreSQL-backed application.

```bash
docker compose -f infrastructure/docker/compose.demo.yaml \
  -f infrastructure/docker/compose.prediction.yaml up --build -d
curl -fsS http://localhost:8080/api/hello
curl -fsS http://127.0.0.1:8090/status
```

Generate traffic on the configured application endpoint, then wait for six valid sample slots. The app may take more than 30 seconds to issue its first forecast because Prometheus needs multiple counter samples to calculate a rate. The Compose overlay requires v2.23.1 or newer for inline configuration. It keeps the predictor and Prometheus ports loopback-bound and adds no training dependencies or scaling controls. On Codex Cloud choose a free application host port such as `ORDER_SERVICE_HOST_PORT=13020`.

| Setting | Default |
| --- | --- |
| `PROMETHEUS_URL` | `http://prometheus:9090` in Compose, `http://127.0.0.1:9090` for direct launches |
| `PROMETHEUS_JOB` | `order-service` |
| `WORKLOAD_ENDPOINT` | `/api/hello`, matched exactly against Prometheus' `uri` label |
| `MODEL_PATH` | Bundled JSON in the container or the repository model for direct launches |
| `PORT` and `PREDICTION_HOST_PORT` | 8090 |
| `PROMETHEUS_HOST_PORT` | 9090 |

Use the route template label for variable paths, such as `/api/orders/{id}`. The model was trained on hello; a route override changes the observed traffic, so validate any resulting forecasts separately.

## HTTP contract and telemetry

| Endpoint | Behavior |
| --- | --- |
| `/health` | 200 when the model and current Prometheus telemetry are healthy. 503 for invalid model, failed or stale telemetry, or inference errors. |
| `/predict` | 200 when a forecast is available, otherwise 503 with its reason. |
| `/status` | Always returns JSON with observed request rate, optional JVM/CPU/p95 metrics, freshness and sample age, model version, status and forecast fields. |
| `/metrics` | Prometheus text format. Exposes availability/freshness gauges and known values. Invalid or missing measurements are omitted. |

Request rate and p95 use the training window of 15 seconds and filter by the exact business URI. The service applies `rate` to each counter series before summing, which lets Prometheus handle resets. The required input is withheld if a discovered replica is down, its scrape is too old or it has no usable rate. JVM and CPU are summed across the Order Service job. Missing optional metrics remain null. A failed poll retries once. Gaps reset forecast history and stale snapshots are invalidated even between polls.

Run the focused tests from the repository root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -S -m unittest discover -s ml/prediction-service -v
```

The overlay declares 10m CPU and 32 MiB memory reservations and 50m CPU and 64 MiB memory limits for the predictor. Compose reservations are not Kubernetes scheduling requests.
