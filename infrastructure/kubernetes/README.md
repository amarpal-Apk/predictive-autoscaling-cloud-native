# Local order-service Kubernetes testbed

This testbed runs on a dedicated local kind cluster named `mtech-order`. The app and PostgreSQL use ClusterIP services. PostgreSQL uses disposable storage and local test credentials. Keep the generated kubeconfig outside Git.

## Deploy on Windows

Run from the repository root with kind, kubectl, and Docker Desktop available.

```powershell
$kubeconfig = Join-Path $env:TEMP 'mtech-order.kubeconfig'
kind create cluster --name mtech-order --kubeconfig $kubeconfig --wait 120s
docker build -t mtech-order-service:testbed -f services/order-service/Dockerfile services/order-service
docker pull postgres:17-alpine
docker pull python:3.12-slim
docker pull grafana/k6:0.57.0
kind load docker-image --name mtech-order mtech-order-service:testbed postgres:17-alpine python:3.12-slim grafana/k6:0.57.0

function Invoke-TestbedKube {
    kubectl --kubeconfig $kubeconfig --context kind-mtech-order @args
    if ($LASTEXITCODE -ne 0) { throw "kubectl exited $LASTEXITCODE" }
}
Invoke-TestbedKube apply -f infrastructure/kubernetes/testbed.yaml
Invoke-TestbedKube -n mtech-order create configmap order-benchmark --from-file=infrastructure/kubernetes/replica_startup.py --from-file=infrastructure/kubernetes/capacity.js --dry-run=client -o yaml |
    kubectl --kubeconfig $kubeconfig --context kind-mtech-order apply -f -
Invoke-TestbedKube apply -f infrastructure/kubernetes/benchmark.yaml
Invoke-TestbedKube -n mtech-order rollout status deployment/postgres --timeout=180s
Invoke-TestbedKube -n mtech-order rollout status deployment/order-service --timeout=180s
Invoke-TestbedKube -n mtech-order rollout status deployment/order-benchmark --timeout=180s
```

The order service requests 50 millicores, 128 MiB RAM and 64 MiB ephemeral storage. Per-replica limits are 200 millicores, 256 MiB RAM and 256 MiB ephemeral storage. Earlier benchmark results retain their original limits and settings. The readiness probe checks Spring readiness and the database. The startup and liveness probes use the Spring liveness group. Keep the replica count at one for capacity tests.

To access the testbed from Windows, run `Invoke-TestbedKube -n mtech-order port-forward service/order-service 18080:8080` and use `http://localhost:18080/api/test`.

## Measure

```powershell
$run = [DateTimeOffset]::UtcNow.ToString("yyyyMMdd'T'HHmmss'Z'")
Invoke-TestbedKube -n mtech-order exec deployment/order-benchmark -c probe -- python /bench/replica_startup.py --trials 5 |
    Tee-Object -FilePath "experiments/results/kubernetes-startup-$run.jsonl"
python infrastructure/kubernetes/measure_capacity.py --kubeconfig $kubeconfig --output "experiments/results/kubernetes-capacity-$run.jsonl"
```

- Startup trials scale from one replica to two with preloaded images. The probe timestamps the scale request, the first direct HTTP 200 from the new pod, and the moment the pod appears as a ready Service endpoint. The later of the last two observations is the measured time to serve. The script scales back to one and waits for cleanup between trials. Polling is approximately 200 ms plus request time.
- Capacity trials send constant-arrival-rate traffic from within the cluster. Each endpoint has a warm-up and increasing-rate screen. The highest confirmed rate must pass two 40-second trials with p95 no higher than 50 ms, HTTP failures at most 1%, zero dropped iterations, at least 99% delivery, and no order-service restart. These are provisional test criteria. Use a fresh filename for each run.
- `/api/test` measures a lightweight HTTP handler. The second benchmark reads a single seeded order through PostgreSQL. The results describe these endpoints with a warm JVM and cached data on one local node. The database and load generator share that node.
