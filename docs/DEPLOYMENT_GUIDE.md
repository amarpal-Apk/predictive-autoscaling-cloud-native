# Portable deployment guide

## Prepare a fresh machine

Use Ubuntu x86-64 with systemd and cgroup v2, either natively or under WSL2. For a demo laptop, prefer at least 16 GiB physical RAM, four available logical CPUs and 15 GiB of free disk. On WSL2, start with a 6 GiB memory ceiling and four logical CPUs on a 16 GiB host. Review host RAM before tuning WSL, and preserve existing `.wslconfig` settings. In PowerShell, run `wsl --version` and `wsl --list --verbose`. Merge `systemd=true` into the existing `[boot]` section of Ubuntu's `/etc/wsl.conf` if necessary. Save Windows and WSL work before `wsl --shutdown`. After restarting Ubuntu, run `systemctl is-system-running` and `stat -fc %T /sys/fs/cgroup`. The cgroup filesystem should report `cgroup2fs`.

Use the [K3s startup runbook](DEMO_GUIDE.md#prepare-the-laptop-before-the-session) for the pinned installer and private kubeconfig. For a dedicated fresh server, leave Metrics Server enabled and disable Traefik and ServiceLB. Inspect an existing cluster first. Avoid concurrent Docker Desktop Kubernetes and Compose workloads during a K3s rehearsal. The portable scripts check prerequisites and resource headroom. System package installation and host configuration remain explicit operator steps. In Ubuntu, install missing baseline tools as needed:

```bash
sudo apt-get update
sudo apt-get install git curl jq python3 unzip
```

Verify the kubeconfig points to your dedicated single node before setting `DEMO_CONTEXT`. The scripts require two logical CPUs, about 3.34 GiB visible RAM, 1.5 GiB available RAM and 5 GiB free in the checkout filesystem for setup and start. Also check the actual containerd filesystem with `sudo df -h /var/lib/rancher/k3s` after K3s is installed, especially if mounted separately.

## Deploy and operate

Follow the [quick start](QUICK_START.md). The namespace is claimed only when freshly created. Existing unmarked namespaces require a separate dedicated cluster for this interface. Start checks the actual imported image IDs before applying manifests, checks the running pod identities after rollout, and selects FIXED. Repeated start applies the same named resources and deliberately returns to FIXED. Allow a minute for the first metrics samples.

| Command | Purpose |
| --- | --- |
| `scripts/setup.sh` | Check host tools, resources, dedicated context, single Ready node and Metrics API. |
| `scripts/start.sh [--grafana]` | Deploy the database-free demo using verified imported images. |
| `scripts/status.sh` | Check workload state, telemetry, dashboard and running image IDs. |
| `scripts/demo.sh fixed\|reactive\|predictive RECEIPT` | Select one replica owner. PREDICTIVE requires the verified receipt directory. |
| `scripts/demo.sh qualify DIR [60\|70]` | Qualify a candidate on this node and Order Service image. Choose a new directory under an existing parent. |
| `scripts/demo.sh run DIR [60\|70]` | Qualify, run the existing five-minute predictive workload, save evidence and return to FIXED. |
| `scripts/demo.sh html\|grafana\|grafana-on\|watch` | Serve local forwards, enable Grafana or observe replica changes. |
| `scripts/stop.sh` | Remove the named demo load Job and its script ConfigMap, then select FIXED. |
| `scripts/cleanup.sh "$DEMO_CONTEXT:predictive-autoscaling"` | Confirm removal of named demo resources. Retains namespace, PostgreSQL, Secrets and persistent data. |

For existing hosted Kind tests, set `DEMO_RUNTIME=kind`, load the verified bundle into the Kind node, and use the repository's [test-only Metrics Server overlay](../infrastructure/kubernetes/lightweight/kind/metrics-server.yaml). The hosted workflow checks out the exact source, verifies the prebuilt image bundle and provisions fresh single-node Kind v0.27.0 clusters using the published Kubernetes v1.32.2 node-image digest. Its separate jobs exercise regression, reactive HPA, dashboards, portable deployment and a 30-minute predictive soak using the same bundle. Follow the [Step 21 validation record](STEP_21_VALIDATION.md) for evidence. Target laptop qualification is a separate gate. The [demo guide](DEMO_GUIDE.md) details real replica observation and fallback options.

## Distribute the prebuilt bundle

Use the versioned [image handoff](CONTAINER_IMAGES.md). Operator-approved draft GitHub Releases can retain the checksum-verified archive and image receipts beyond Actions retention. The same files work offline for application images. Pre-stage the supporting images on the target or mirror them under their existing names before disconnecting.
