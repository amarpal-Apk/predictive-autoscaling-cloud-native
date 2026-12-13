# Demo troubleshooting

Use the dedicated K3s context and the `predictive-autoscaling` namespace. Capture evidence before changing modes or deleting temporary Jobs. Start with `kubectl -n predictive-autoscaling get pods,deploy,svc,hpa,job` and `kubectl -n predictive-autoscaling get events --sort-by=.lastTimestamp`.

| Symptom | Inspect and recover |
| --- | --- |
| Node is unready or API unavailable | In WSL run `systemctl status k3s`, `sudo journalctl -u k3s -n 100 --no-pager` and `kubectl get nodes -o wide`. Confirm systemd, private kubeconfig and WSL networking. |
| `ImagePullBackOff` | Describe the pod and list containerd images with `sudo k3s ctr images list`. Confirm imported lightweight aliases and exact supporting tags. Verify the archive checksum, import again if needed and restart only the affected demo Deployment. |
| Unhealthy Order Service or PostgreSQL connection errors | Check the selected Spring profile and explicit Deployment environment overrides before changing anything. The demo ConfigMap selects `demo`. Preserve full-mode settings and use a dedicated context for the demo. |
| Metrics Server or HPA is unavailable | Check `kubectl get apiservice v1beta1.metrics.k8s.io`, `kubectl top pods -n predictive-autoscaling` and Metrics Server logs. Check the packaged K3s deployment and its effective resources. |
| Forecast is absent or stale | Verify independent Prometheus target health and a live hello counter. Start low Service traffic and allow six consecutive five-second samples. A new replica can temporarily interrupt complete telemetry. Inspect `/status` for `metrics_fresh`, `metrics_age_seconds`, model version and scaling reason. |
| Predictive stays in dry-run or a write is denied | Confirm the local node/image qualification and `/status` mode. Use `demo.sh predictive <receipt>`, which disables the old writer first. Check the scoped predictive role binding. Ensure HPA is absent before predictive writes. |
| Mode switch reports a lock | Inspect `kubectl -n predictive-autoscaling get cm order-service-mode-transition -o yaml` and confirm no switch is still running. Preserve the current writer state while diagnosing, then remove the abandoned lock only after confirming that the operation stopped. Rerun FIXED and inspect HPA and the predictive role binding. |
| Second pod is slow or never Ready | Describe the new pod, check startup/readiness events, node CPU and memory, and cgroup limits. A configured replica can take tens of seconds to become Ready. Check cooldown and fresh telemetry before issuing another switch. |
| Dashboard opens in WSL but not Windows | Keep the Service port-forward on `127.0.0.1`. In WSL check `curl -fsS http://127.0.0.1:8090/dashboard`, then from PowerShell check `Invoke-WebRequest http://127.0.0.1:8090/dashboard`. Diagnose localhost forwarding, VPN or a port collision. |
| Grafana shows no data | Check provisioned Prometheus data-source health, the selected time window, and live traffic. The HTML dashboard remains independently available. |
| Pressure, restart, OOM or k6 drops | Stop the current Job with `demo.sh stop-load` and record its logs if still available. Capture `kubectl top`, events, node pressure and cgroup evidence. Disable optional Grafana if needed. Repeat the local gate after determining the cause. |

Use the [recorded fallback](DEMO_GUIDE.md#recorded-results-fallback) when local gates fail or live telemetry is unreliable.

## Portable deployment checks

- **Context mismatch or unowned namespace.** Run `kubectl config get-contexts` and compare the chosen dedicated kubeconfig with `DEMO_CONTEXT`. Use a fresh dedicated cluster for the portable namespace. Leave an existing deployment intact.
- **Image mismatch.** Verify the bundle checksum, confirm `DEMO_IMAGE_RECEIPT` is an absolute path, and import the correct bundle into the selected runtime. If old pods keep using an earlier image under the same alias, restart only the two demo Deployments after import and rerun `scripts/status.sh`.
- **Resource or metrics gate.** Check available Windows and Linux RAM, free space on the runtime volume, `kubectl describe node`, and `kubectl -n kube-system rollout status deployment/metrics-server`. Pause competing workloads normally. Reduce optional workload use before rehearsal.
- **Stale or mismatched capacity receipt.** Qualify again after changing the node or Order Service image. Check the prior run's evidence before using `scripts/stop.sh` and rerunning.


## Hosted bundle and security checks

- **A completed scan fails CI.** Open the image-security artifact and check `security-summary.json` for the policy result. The raw reports retain all findings. A critical or high match fails policy even when the scanner finishes successfully.
- **The hosted stability job fails.** Inspect its `exit-status.txt`, `soak/review.json`, `warnings.json` and `stop.log` in the Kind artifact. A missing review can indicate a failure before or during load collection. The latest [Step 21 record](STEP_21_VALIDATION.md) links the actual run and evidence.

## Presentation recovery

| Symptom | Action |
| --- | --- |
| Internet unavailable or Actions artifact expired | Use the offline copy of the verified archive and receipt. If it was never staged, use the recorded fallback. Rebuilding from an authorized revision is a separate pre-demo task and produces new identities that require validation. |
| Images missing or mismatched | Import the verified bundle into the local K3s containerd namespace and rerun the image identity and preflight checks. |
| Context mismatch | Inspect `kubectl config get-contexts`. Select the dedicated kubeconfig and exact context. Leave any unowned namespace untouched. |
| Metrics Server unavailable | Inspect `kubectl -n kube-system rollout status deploy/metrics-server` and `kubectl get apiservice v1beta1.metrics.k8s.io`. Restore the packaged K3s Metrics Server before continuing. |
| Prometheus stale or forecast absent | Inspect Prometheus targets, Ready pods and predictor health. Wait for consecutive fresh samples. Use the recorded fallback if the forecast still fails. |
| Capacity receipt rejected | Requalify on the same node with the running image. Leave predictive writes disabled until qualification passes. |
| Slow K3s or pod readiness | Inspect `kubectl describe node`, rollout status and pod events. Budget the full measured readiness delay. |
| CPU throttling or resource pressure | Check `kubectl top pods`, node conditions and available Windows/WSL memory. Pause competing workloads with their normal controls. Leave the frozen limits in place. |
| Dashboard port-forward failed | Run `scripts/demo.sh html` again in a dedicated terminal after checking that port 8090 is free and the Service endpoints are Ready. Continue with console evidence or recorded fallback while the browser is unavailable. |
| Interrupted or failed workload | Inspect the presentation `exit-status.txt`, `live-load.log` and `recovery.log`. If recovery could not reach Kubernetes, restore access and run `scripts/stop.sh` before proceeding. |
