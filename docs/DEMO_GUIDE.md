# Predictive Autoscaling for Microservices — 15-minute live demo

**Live readiness requires a recorded pass on the actual Windows 11/WSL2/K3s laptop.** Use the rehearsal gate below before scheduling the live session. The current status and hosted results are in the [release validation record](FINAL_INTEGRATION.md).

Use the [portable quick start](QUICK_START.md) on a fresh dedicated environment. It wraps the same qualification and mode controls used by the detailed sequence below.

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
git clone --branch fix/final-audit-closure https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native.git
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

Follow the [prebuilt container handoff](CONTAINER_IMAGES.md) to download, verify and import the patched application images, deploy them, and check the running pod identities. The archived research images are evidence for their original experiments. Use the patched bundle for this rehearsal.

From the repository root in WSL, with the kubeconfig exported above:

```bash
demo=infrastructure/kubernetes/lightweight/demo
bash "$demo/demo.sh" resources
bash "$demo/demo.sh" preflight
```

Preflight checks node and Metrics API readiness, the demo profile, frozen limits, pod readiness, Hello World, Prometheus targets, the model and the dashboard route. The separate identity check in the handoff verifies the exact release digests. Continue with local capacity qualification and the stability checks below.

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

Use the [guided 15-minute sequence](15_MINUTE_DEMO.md) and [pre-demo checklist](DEMO_CHECKLIST.md). They cover prequalification, dashboard forwarding, receipt-gated load, successful and interrupted cleanup, and the recorded fallback.

## Recorded-results fallback

Label the screen **Recorded hosted Kind results — not live**. Open the [actual matched-run evidence](../experiments/evaluation/20261212T094046Z-48958992647/) and its [research report](EXPERIMENT_RESULTS.md). Use the replica, workload, latency and resource charts, then the k6 receipts. Open the [recorded browser screenshots](../experiments/rehearsals/20261212T103047Z-48963541216/) from the hosted Kubernetes integration run. If the laptop stops serving fresh data, explain the failure, label any browser screenshots as recorded, and keep the fallback visually distinct from the live UI.

## Read the display

- Current request rate, P95 latency, aggregate JVM process CPU, and JVM memory come from Prometheus. CPU is shown as a percentage of a single CPU core across reporting JVMs. It uses a different denominator from the HPA’s per-pod utilization relative to CPU requests. The health strip reports the prediction application’s health, while the Order Service section reports pod readiness.
- The workload chart plots actual samples at their observation times and predictions at their target forecast timestamps. The dotted vertical line marks the current time. Both charts support two-, five-, and ten-minute windows. The browser retains at most 150 points per series, discards old samples, and leaves gaps where data is missing. A reload starts a new chart history.
- Replica counts come from the controller’s Kubernetes observation. Pod cards show actual pods as running and ready, starting and waiting for readiness, or unavailable because of conditions such as scheduling errors, container startup failures, or termination. A dash indicates unavailable telemetry. A measured zero is shown as zero.
- The scaling history shows the latest in-memory predictor decisions and HPA scale observations. HPA observations use Kubernetes’ last scale timestamp and may lack a known previous replica count. The dashboard updates every five seconds and clears live tiles if it loses its connection to the prediction application.
