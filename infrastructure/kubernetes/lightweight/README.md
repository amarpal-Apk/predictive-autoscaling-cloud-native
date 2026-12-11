# Lightweight Kubernetes demo

The namespace is `predictive-autoscaling`. The stack starts one Order Service replica using the existing database-free Spring `demo` profile. The JVM flags come from the existing image entrypoint, and the application configuration sets Tomcat to 10 maximum threads and 2 spare threads. The Python app serves the existing 30-second Linear Regression forecast after six consecutive five-second observations. It has no Kubernetes API credentials. Prometheus can list and watch pods only in this namespace.

## WSL2 and single-node K3s

Use Windows 11, a current WSL2 Ubuntu distribution, and an x86-64 laptop. Check `wsl --version` and `wsl -l -v` in PowerShell. Add the following to `/etc/wsl.conf` in Ubuntu, run `wsl --shutdown` in PowerShell, and reopen Ubuntu.

```ini
[boot]
systemd=true
```

Check `systemctl is-system-running` and cgroup v2 with `stat -fc %T /sys/fs/cgroup`. Keep the checkout and image archives on the WSL Linux filesystem. Stop the project’s Compose workloads and disable Docker Desktop Kubernetes before starting K3s. K3s uses its bundled containerd. Check WSL DNS and outbound HTTPS to the image registries and allow cluster traffic between pods, the API server and the kubelet. Use the default NAT networking and Windows localhost forwarding, or use WSL mirrored networking if already configured. In WSL, verify localhost access directly if a Windows firewall or VPN interferes with forwarding.

On a dedicated demo node, merge the following into `/etc/rancher/k3s/config.yaml` before installing a supported K3s release. Verify there are no existing Traefik ingress or ServiceLB dependencies before changing an existing server. Restart an existing K3s installation with `sudo systemctl restart k3s` after making the change.

```yaml
disable:
  - traefik
  - servicelb
```

```bash
sudo k3s kubectl get nodes
sudo k3s kubectl -n kube-system rollout status deploy/metrics-server
sudo k3s kubectl -n kube-system set resources deploy/metrics-server -c metrics-server \
  --requests=cpu=25m,memory=32Mi --limits=cpu=50m,memory=128Mi
sudo k3s kubectl -n kube-system rollout status deploy/metrics-server
```

Recheck the packaged Metrics Server resources after K3s restarts or upgrades and reapply the settings if K3s reconciles them. The Metrics Server manifest in `kind/` is for temporary Kind clusters.

## Deploy prebuilt images

Download the `lightweight-images-*` artifact from a successful Lightweight Kubernetes Actions run for the revision being deployed. The archive contains `order-service:lightweight` and `prediction-service:lightweight` for linux/amd64. Use a clean demo runtime or restart both Deployments after importing an updated archive under these tags.

```bash
gzip -dc lightweight-images.tar.gz | sudo k3s ctr images import -
sudo k3s ctr images ls
export KUBECONFIG=/path/to/your/k3s-kubeconfig
dir=infrastructure/kubernetes/lightweight
kubectl apply -f "$dir/order.yaml"
kubectl apply -f "$dir/base"
kubectl -n predictive-autoscaling rollout status deploy/order-service
kubectl -n predictive-autoscaling rollout status deploy/prometheus
kubectl -n predictive-autoscaling rollout status deploy/prediction-service
kubectl -n predictive-autoscaling top pods
```

Use a private copy of `/etc/rancher/k3s/k3s.yaml` as the kubeconfig for your local user, or use `sudo k3s kubectl`. Supporting containers use versioned public images. Pre-pull them with `sudo k3s ctr images pull docker.io/<image>:<tag>` if demo-day networking is constrained.

The Services are ClusterIP. To inspect the singleton tools from a laptop browser, forward their Services on loopback in separate shells.

```bash
kubectl -n predictive-autoscaling port-forward svc/prometheus 9090:9090
kubectl -n predictive-autoscaling port-forward svc/prediction-service 8090:8090
```

Prometheus discovers ready Order Service pods by name and scrapes each pod IP every five seconds. Its allowlist retains request counters and histograms plus the JVM and CPU metrics used by the predictor. It omits probe routes and applies a per-target sample ceiling. TSDB retention is one hour with a 64 MB block budget and a 192 MiB ephemeral volume limit that allows room for the WAL. That storage is disposable. The prediction API exposes `/status`, `/health`, `/predict` and `/metrics`. Send hello traffic to warm up the forecast.

## Service load and replica bounds

The default fixed experiment starts at one replica. Use only 1 or 2 replicas for manual experiments. The optional CPU HPA enforces that range in reactive mode. Delete the HPA before manual scaling or introducing a predictive replica writer. The Python application serves forecasts and starts in dry-run mode. See the [predictive controller guide](../../../docs/PREDICTIVE_AUTOSCALING.md) for capacity qualification and mode transitions.

```bash
kubectl -n predictive-autoscaling scale deploy/order-service --replicas=2
kubectl -n predictive-autoscaling rollout status deploy/order-service
kubectl apply -f "$dir/load.yaml"
kubectl -n predictive-autoscaling wait --for=condition=complete job/hello-smoke --timeout=180s
kubectl -n predictive-autoscaling logs job/hello-smoke
kubectl -n predictive-autoscaling delete job hello-smoke
```

k6 runs at 20 requests per second for 90 seconds against the Order Service ClusterIP. Fresh HTTP connections exercise Service routing at two replicas. In Prometheus, check `up{job="order-service"}` and `sum by(pod) (rate(http_server_requests_seconds_count{job="order-service",uri="/api/hello",status="200"}[30s]))` during load. To rehearse for 15 minutes, delete any completed Job and apply a temporary copy of `load.yaml` with the Job’s `DURATION` set to `15m`. Use a UTC run ID for logs and record k6's exit status, per-pod health and metrics, restarts, pressure, and Windows/WSL resource usage.

For the optional CPU HPA, apply `optional/hpa.yaml` and inspect `kubectl -n predictive-autoscaling get hpa`. Its initial target is 70% of the Order Service CPU request.

## Optional services

Apply `optional/grafana.yaml` for technical monitoring with a preconfigured Prometheus datasource. For local viewing, run `kubectl -n predictive-autoscaling port-forward svc/grafana 3000:3000`. Grafana enables anonymous viewer access for this private demo namespace. Keep the forward local.

For PostgreSQL-backed CRUD, supply a password via a Kubernetes Secret and deploy the optional database. The deployment defaults to the same `orders` database and user as the application. It uses disposable storage for local testing. Use a separately managed PostgreSQL instance with durable storage for data you need to retain.

```bash
# Create a private file containing the database password with no trailing newline.
kubectl -n predictive-autoscaling create secret generic order-database \
  --from-file=DB_PASSWORD=/path/to/private/password-file
kubectl apply -f "$dir/optional/postgres.yaml"
kubectl -n predictive-autoscaling rollout status deploy/postgres
kubectl -n predictive-autoscaling set env deploy/order-service \
  --from=secret/order-database DB_HOST=postgres SPRING_PROFILES_ACTIVE=default
kubectl -n predictive-autoscaling rollout status deploy/order-service
```

For an existing database, supply its host and any other `DB_*` overrides supported by the application in the same Deployment. To return to the demo, remove `DB_HOST`, `DB_PASSWORD` and the explicit `SPRING_PROFILES_ACTIVE` override with `kubectl set env` and wait for rollout. The ConfigMap supplies `demo` again.

## Remote validation

The Lightweight Kubernetes workflow builds the two existing application Dockerfiles and runs `kind/verify.sh` in a disposable Linux Kind v1.32.2 cluster. The Kind-only Metrics Server manifest permits the test node’s self-signed kubelet certificate. The workflow checks one and two ready Order Service targets, passing HTTP and route metrics on each pod behind the same Service, live forecasts, Grafana, HPA CPU metrics, and PostgreSQL-backed REST. The run artifacts include image IDs, k6 logs, resource snapshots, cgroup quotas and throttling counters, and the validation script’s exit status. A hosted run covers Linux Kind. Rehearse separately on WSL2/K3s for laptop-specific results.
