# Predictive Autoscaling for Microservices

This project studies predictive autoscaling for a Java 17/Spring Boot Order Service. The [lightweight Kubernetes demo](infrastructure/kubernetes/lightweight/README.md) runs the service, Prometheus and the Python predictor on a single K3s node, with temporary Kind clusters for remote testing.

## Demo and research

- [Final borrowed-laptop handoff](docs/FINAL_HANDOFF.md) and [release manifest](docs/RELEASE_MANIFEST.json)
- [M.Tech report](docs/academic/FINAL_PROJECT_REPORT.md), [faculty presentation](docs/academic/PRESENTATION_OUTLINE.md), and [viva preparation](docs/academic/VIVA_QUESTIONS.md)
- [Guided 15-minute demonstration](docs/15_MINUTE_DEMO.md) and [operator checklist](docs/DEMO_CHECKLIST.md)
- [Step 21 clean-runner validation and container hardening](docs/STEP_21_VALIDATION.md)
- [Portable deployment quick start](docs/QUICK_START.md) and [fresh-machine deployment guide](docs/DEPLOYMENT_GUIDE.md)
- [Windows/WSL2 preflight, local rehearsal and 15-minute sequence](docs/DEMO_GUIDE.md)
- [Final integration evidence and readiness status](docs/FINAL_INTEGRATION.md)
- [Measured comparison of fixed, reactive and predictive autoscaling](docs/EXPERIMENT_RESULTS.md)
- [Troubleshooting and recorded-results fallback](docs/TROUBLESHOOTING.md)

Use the prebuilt images for the laptop demo. The PostgreSQL-backed Compose instructions below are for normal development and should run separately from K3s.

## Repository layout

- `services/order-service/` — Spring Boot REST API, PostgreSQL persistence, and tests.
- `services/api-gateway/` and `services/catalog-service/` retain placeholders for excluded services.
- `infrastructure/docker/` — Docker Compose deployment for PostgreSQL and the order service.
- `infrastructure/monitoring/` — monitoring configuration.
- `infrastructure/kubernetes/` — Kubernetes manifests.
- `ml/training/` — model training code.
- `ml/prediction-service/` contains the predictor image definition. The Python application runs inference and [the Kubernetes controller](ml/autoscaling.py) in the same process.
- `ml/scaling-controller/` retains a historical placeholder.
- `load-tests/k6/` — k6 load tests.
- `experiments/` — datasets and experiment results.
- `docs/` — architecture, research, and progress documentation.
- `.github/` — workflow and issue-template configuration.

## Order service

See [`services/order-service/README.md`](services/order-service/README.md) for requirements, API endpoints, tests, and local/containerized run instructions.

Set `DB_PASSWORD` for the local database before running Compose from the repository root. Use the existing password when reusing a PostgreSQL volume. See the [Order Service setup](services/order-service/README.md).

```powershell
docker compose -f infrastructure\docker\compose.yaml up --build -d
```

## Load test

Install [k6](https://grafana.com/docs/k6/latest/set-up/install-k6/), start the order service, then run from the repository root:

```powershell
k6 run load-tests\k6\load-test.js
```

The test creates, retrieves, and lists orders against `http://localhost:8080`. To target another service URL, set `BASE_URL`:

```powershell
$env:BASE_URL = "http://localhost:8080"
k6 run load-tests\k6\load-test.js
```

## Live demonstration dashboard

The existing prediction application serves the read-only **Predictive Autoscaling for Microservices** dashboard at `/dashboard`. Open it to follow live request rates, forecasts, replica readiness, and scaling decisions without Grafana. See the [demo guide](docs/DEMO_GUIDE.md) for the URL, operating modes, and telemetry sources.

For Prometheus-backed technical monitoring and historical analysis, use the optional [Grafana dashboard](docs/GRAFANA_MONITORING.md).
