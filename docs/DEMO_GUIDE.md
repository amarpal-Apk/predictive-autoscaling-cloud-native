# Predictive Autoscaling for Microservices — 15-minute live demo

**Live readiness requires a recorded pass on the actual Windows 11/WSL2/K3s laptop.** Use the rehearsal gate below before scheduling the live session. The current status and hosted results are in the [release validation record](FINAL_INTEGRATION.md).

## Prepare the laptop before the session

Use the Windows 11 Intel Core i5-8265U laptop with 8 GB RAM and an Ubuntu WSL2 distribution. In PowerShell, substitute the installed distribution name shown by `wsl -l -v` if needed.

```powershell
wsl --version
wsl -l -v
Get-CimInstance Win32_OperatingSystem |
    Select-Object TotalVisibleMemorySize, FreePhysicalMemory
Get-PSDrive -PSProvider FileSystem | Select-Object Name, Used, Free
wsl -d Ubuntu
```

Keep the checkout and image archive on the WSL filesystem. Shut down the project's Compose stack with `docker compose -f infrastructure/docker/compose.yaml stop` from the repository root and disable Docker Desktop Kubernetes before starting K3s. Keep existing database volumes. On a dedicated Ubuntu distribution, merge `[boot]` and `systemd=true` into `/etc/wsl.conf` while preserving its other settings. Apply the change with `wsl --shutdown` in PowerShell, then reopen Ubuntu. Confirm `systemctl is-system-running` and `stat -fc %T /sys/fs/cgroup`. The latter should report `cgroup2fs`.

For a fresh WSL checkout before the pull request is merged:

```bash
git clone --branch release/demo-ready https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native.git
cd predictive-autoscaling-cloud-native
```

Use the existing K3s server if configured. For a **new dedicated demo server**, put the following in `/etc/rancher/k3s/config.yaml`. On an existing server, change these settings only after checking for dependent applications.

```yaml
disable:
  - traefik
  - servicelb
```

For a fresh install, download and use the official installer for a pinned release. The actual laptop version goes in the rehearsal receipt.

```bash
curl -fL https://get.k3s.io -o /tmp/install-project-k3s.sh
sudo env INSTALL_K3S_VERSION='v1.35.11+k3s1' sh /tmp/install-project-k3s.sh
```

On either an existing or new dedicated server, start K3s and use its kubeconfig. Install `jq`, `python3`, and `curl` if missing. K3s normally installs a `kubectl` alias. If one is missing, create a shim in a writable directory on your WSL `PATH` containing `exec k3s kubectl "$@"` under a Bash shebang.

```bash
sudo systemctl start k3s
install -d -m 700 "$HOME/.kube"
sudo install -o "$(id -un)" -g "$(id -gn)" -m 600 \
  /etc/rancher/k3s/k3s.yaml "$HOME/.kube/k3s-demo.yaml"
export KUBECONFIG="$HOME/.kube/k3s-demo.yaml"
kubectl get nodes -o wide
kubectl -n kube-system rollout status deploy/metrics-server --timeout=120s
kubectl -n kube-system set resources deploy/metrics-server -c metrics-server \
  --requests=cpu=25m,memory=32Mi --limits=cpu=50m,memory=128Mi
kubectl -n kube-system rollout status deploy/metrics-server --timeout=120s
```

Download and unzip the [commit-tagged, checksum-verified research images](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48958992647/artifacts/16610645567) into `$HOME/demo-images` on WSL while the artifact is available. The release keeps the application build inputs unchanged. The images include the tags expected by the manifests. If the download expired, use the newest successful Lightweight Kubernetes image artifact as documented in the [deployment guide](../infrastructure/kubernetes/lightweight/README.md#deploy-prebuilt-images). Record the source run and image IDs at rehearsal. Perform image builds and ML training remotely.

```bash
(cd "$HOME/demo-images" && sha256sum -c images.sha256)
gzip -dc "$HOME/demo-images/images.tar.gz" | sudo k3s ctr images import -
sudo k3s ctr images list | grep -E 'order-service:lightweight|prediction-service:lightweight'
sudo k3s ctr images pull docker.io/prom/prometheus:v3.5.0
sudo k3s ctr images pull docker.io/grafana/k6:0.57.0
# Optional technical dashboard image
sudo k3s ctr images pull docker.io/grafana/grafana:12.1.1
```

From the repository root in WSL:

```bash
demo=infrastructure/kubernetes/lightweight/demo
bash "$demo/demo.sh" resources
bash "$demo/demo.sh" deploy
bash "$demo/demo.sh" preflight
# If reusing an existing dedicated demo stack after importing newer aliases:
kubectl -n predictive-autoscaling rollout restart deploy/order-service deploy/prediction-service
bash "$demo/demo.sh" preflight
```

Use `rollout restart` only after an image update. The preflight checks the single node, Metrics API, image IDs, health probes, exact Hello World body, Prometheus pod targets, predictor model and dashboard route. Before the session, additionally confirm fresh forecasts under load and pass the local capacity and stability checks.

## Laptop qualification and 30-minute stability rehearsal

Start with one replica, a stopped load Job and the database-free demo profile. The script warms the application at 5 RPS, qualifies the 70 RPS candidate using existing k6 thresholds, and records a receipt. It then runs three continuous high/low cycles with predictive writes enabled and collects actual evidence. A failed capacity check leaves the stack in FIXED. Use 60 RPS only by qualifying it in a separate run. Use the same equivalent supporting components and images that will run in the session.

```bash
demo=infrastructure/kubernetes/lightweight/demo
bash "$demo/demo.sh" grafana-on                      # omit if Grafana is excluded
mkdir -p rehearsal
run="rehearsal/$(date -u +%Y%m%dT%H%M%SZ)-wsl-k3s"
python3 "$demo/soak.py" "$run" --capacity 70 --minutes 30
python3 "$demo/review.py" "$run"                     # add --without-grafana if excluded
kubectl -n predictive-autoscaling get events --sort-by=.lastTimestamp > "$run/events.txt"
free -h > "$run/wsl-free-after.txt"
kubectl describe node > "$run/node-after.txt"
bash "$demo/demo.sh" clean-load
bash "$demo/demo.sh" fixed
```

Record PowerShell available RAM before, during and after the test. Record browser render/refresh and Windows localhost forwarding in the local receipt. Open the dashboard during at least one scale-up and scale-down. Save errors, OOM/restarts, throttling, disk pressure, backup configuration and resume steps in the same run directory. Require the review gates, usable live dashboards and a separate timed 15-minute rehearsal. API response timing from the script includes `kubectl` and proxy overhead, so this is distinct from a browser render or model inference benchmark.

If you only need to renew a local receipt before rehearsing:

```bash
demo=infrastructure/kubernetes/lightweight/demo
receipt="rehearsal/$(date -u +%Y%m%dT%H%M%SZ)-qualification"
python3 "$demo/soak.py" "$receipt" --capacity 70 --qualify-only
```

For the commands below, set `receipt` to the actual passing local run directory and `safe=$(jq -er .verified_rps "$receipt/capacity.json")`. A receipt from another node or Order Service image fails the predictive-mode check.

Rehearse REACTIVE separately if you plan to show its live transition. Observe the workload and HPA from different tabs so you can catch the scale request and readiness change.

```bash
bash "$demo/demo.sh" reactive
kubectl -n predictive-autoscaling get hpa order-service
python3 "$demo/soak.py" "rehearsal/$(date -u +%Y%m%dT%H%M%SZ)-reactive" \
  --capacity "$safe" --minutes 5 --mode REACTIVE --load-only
bash "$demo/demo.sh" clean-load
bash "$demo/demo.sh" fixed
```

## Run the 15-minute demonstration

Keep the host deployment, health checks and local qualification outside the timed session. In two WSL tabs, start the singleton dashboard forwards:

```bash
export KUBECONFIG="$HOME/.kube/k3s-demo.yaml"
bash infrastructure/kubernetes/lightweight/demo/demo.sh html
# Separate tab, optional
bash infrastructure/kubernetes/lightweight/demo/demo.sh grafana
```

From Windows PowerShell:

```powershell
Start-Process 'http://127.0.0.1:8090/dashboard'
# Optional
Start-Process 'http://127.0.0.1:3000/d/predictive-autoscaling'
```

Use another WSL tab for `bash "$demo/demo.sh" watch`. The load always enters via the Kubernetes Service, which can distribute across ready pods.

| Time | Demonstrate |
| --- | --- |
| 0:00–2:00 | Explain the problem and the 1–2 replica resource budget. Show FIXED with one ready pod, the Hello World route and Prometheus targets. |
| 2:00–4:00 | Start a 45-second FIXED smoke load. Show observed and forecast rates and explain the 30-second target. Compare the HPA and predictive inputs. |
| 4:00–4:45 | Select REACTIVE and show its Metrics Server CPU target. Exercise reactive scaling here only if its short sequence passed locally. Otherwise show the recorded reactive sequence and identify it as recorded. |
| 4:45–11:15 | Select PREDICTIVE using the local receipt. Start the five-minute controlled load. Show the applied reason, starting pod, two ready pods and separate Prometheus targets, then return to one after the low phase. |
| 11:15–13:45 | Present the matched study. Explain why the predictor did not anticipate the first crossings, the SLA and replica-second trade-off, and the WSL2 versus Kind distinction. |
| 13:45–15:00 | Return to FIXED, stop the temporary load and close Grafana if used. Summarize limitations and take questions. |

Commands for the phases, run from the repository root:

```bash
demo=infrastructure/kubernetes/lightweight/demo
dir=infrastructure/kubernetes/lightweight
ns=predictive-autoscaling
bash "$demo/demo.sh" fixed
sed 's/value: "90s"/value: "45s"/' "$dir/load.yaml" | kubectl apply -f -
kubectl -n "$ns" wait --for=condition=complete job/hello-smoke --timeout=95s
kubectl -n "$ns" logs job/hello-smoke
proxy="/api/v1/namespaces/$ns/services"
kubectl get --raw "$proxy/prediction-service:8090/proxy/health" | jq -e .healthy
kubectl get --raw "$proxy/prediction-service:8090/proxy/predict" |
  jq -e 'select(.metrics_fresh and .prediction_available) |
    {current_request_rate_rps, predicted_request_rate_rps, target_forecast_timestamp}'
kubectl get --raw "$proxy/prometheus:9090/proxy/api/v1/query?query=up%7Bjob%3D%22order-service%22%7D" |
  jq '.data.result[] | {pod: .metric.pod, up: .value[1]}'
kubectl -n "$ns" delete job,configmap hello-smoke

bash "$demo/demo.sh" reactive
kubectl -n "$ns" get hpa order-service
kubectl -n "$ns" get --raw /api/v1/namespaces/"$ns"/services/prediction-service:8090/proxy/status |
  jq '.scaling | {operating_mode, mode, ready_replicas}'

# receipt is a real local run directory from qualification or the stability rehearsal
safe=$(jq -er .verified_rps "$receipt/capacity.json")
bash "$demo/demo.sh" predictive "$receipt"
python3 "$demo/soak.py" "rehearsal/$(date -u +%Y%m%dT%H%M%SZ)-live" \
  --capacity "$safe" --minutes 5 --mode PREDICTIVE --load-only
bash "$demo/demo.sh" clean-load
bash "$demo/demo.sh" fixed
bash "$demo/demo.sh" grafana-off
```

Allow the warm-up and readiness time measured during rehearsal. If scaling misses the 11:15 transition to the results segment, use the recorded fallback. If a mode transition fails, stop the active Job with `bash "$demo/demo.sh" stop-load`, inspect the [troubleshooting guide](TROUBLESHOOTING.md), and select FIXED if possible. Leave K3s running if it serves other work. On the dedicated demo context only, `bash "$demo/demo.sh" cleanup` removes the demo Deployments, Services and ConfigMaps by name. The namespace, PostgreSQL resources, secrets and persistent volumes are retained. Stop port-forwards with Ctrl+C.

## Recorded-results fallback

Label the screen **Recorded hosted Kind results — not live**. Open the [actual matched-run evidence](../experiments/evaluation/20261212T094046Z-48958992647/) and its [research report](EXPERIMENT_RESULTS.md). Use the replica, workload, latency and resource charts, then the k6 receipts. Open the [recorded browser screenshots](../experiments/rehearsals/20261212T103047Z-48963541216/) from the hosted Kubernetes integration run. If the laptop stops serving fresh data, explain the failure, label any browser screenshots as recorded, and keep the fallback visually distinct from the live UI.

## Read the display

- Current request rate, P95 latency, aggregate JVM process CPU, and JVM memory come from Prometheus. CPU is shown as a percentage of a single CPU core across reporting JVMs. It uses a different denominator from the HPA’s per-pod utilization relative to CPU requests. The health strip reports the prediction application’s health, while the Order Service section reports pod readiness.
- The workload chart plots actual samples at their observation times and predictions at their target forecast timestamps. The dotted vertical line marks the current time. Both charts support two-, five-, and ten-minute windows. The browser retains at most 150 points per series, discards old samples, and leaves gaps where data is missing. A reload starts a new chart history.
- Replica counts come from the controller’s Kubernetes observation. Pod cards show actual pods as running and ready, starting and waiting for readiness, or unavailable because of conditions such as scheduling errors, container startup failures, or termination. A dash indicates unavailable telemetry. A measured zero is shown as zero.
- The scaling history shows the latest in-memory predictor decisions and HPA scale observations. HPA observations use Kubernetes’ last scale timestamp and may lack a known previous replica count. The dashboard updates every five seconds and clears live tiles if it loses its connection to the prediction application.
