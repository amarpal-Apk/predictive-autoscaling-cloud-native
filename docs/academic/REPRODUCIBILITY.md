# Reproducibility and handoff

## Preserve the evidence scopes

| Scope | Source and durable evidence |
| --- | --- |
| Dataset and model | [Two independent hello batches](../../experiments/datasets/hello/v1/), [frozen JSON, predictions and metrics](../../experiments/results/hello-linear-20261211T111143Z/), [collection workflow run](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48767369134) |
| Historical comparison | [24-trial dataset, plots, telemetry and receipts](../../experiments/evaluation/20261212T094046Z-48958992647/), [study workflow run](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48958992647), experimental image source `2aec0e972588af3d9e32f628b64131f2457886e1` |
| Hardened demo images | [Step 21 checksums, manifest and config digests](../../experiments/audits/20261213T074404Z-step21/security/), [Step 21 build and soak](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49083330835), image source `c32ff18b0357785e52ff64c9e6d3e94beec22702` |
| Guided demo | [Step 22 live, browser and recovery receipts](../../experiments/rehearsals/20261213T104730Z-step22/), [guided CI](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49100149747), tested wrapper `683f9a7` and documented head `64b58f51640935a5c039106f2de27f701ad3d40a` |

## Prepare a fresh machine

Use an isolated x86-64 Ubuntu machine or Windows 11 with Ubuntu WSL2, systemd and cgroup v2. The deployment guide recommends a 16 GiB replacement laptop, four available logical CPUs and at least 15 GiB free disk. Measure the host's actual headroom. Install K3s using the [deployment guide](../DEPLOYMENT_GUIDE.md) and [pinned K3s instructions](../DEMO_GUIDE.md). Retain Metrics Server. Use a private dedicated kubeconfig and install Git, curl, jq, Python 3, unzip and kubectl. The project deploys prebuilt images, so it does not require a local Java build or model training.

```bash
git clone --branch fix/final-audit-closure \
  https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native.git
cd predictive-autoscaling-cloud-native
export KUBECONFIG="$HOME/.kube/k3s-demo.yaml"
kubectl config get-contexts
export DEMO_CONTEXT=default # Replace with the exact dedicated context if different.
export DEMO_RUNTIME=k3s
scripts/setup.sh
```

## Verify and import the image archive

Use the [Step 21 image handoff](../CONTAINER_IMAGES.md#step-21-hardened-bundle) for the authenticated download, exact archive SHA256 and import commands. Keep an authenticated offline copy of `lightweight-images.tar.gz` and the adjacent checksum and image ID files before expiration. The [checked-in Step 21 receipt](../../experiments/audits/20261213T074404Z-step21/security/lightweight-images.sha256) is the durable checksum reference.

```bash
(
  set -euo pipefail
  cd "$HOME/demo-images/49083330835-1"
  printf '%s  %s\n' 3d224f0dca2b57f5b177b1b7c5583d7ff22641ee5fe73bb0d16477395e7cded3 \
    lightweight-images.tar.gz | sha256sum -c
  gzip -dc lightweight-images.tar.gz | sudo k3s ctr -n k8s.io images import -
)
export DEMO_IMAGE_RECEIPT="$HOME/demo-images/49083330835-1/lightweight-images.ids"
scripts/start.sh
scripts/status.sh
```

If the artifact expires and no validated copy exists, rebuild from the pinned source in an authorized hosted run. Recheck the new digests, scans and relevant tests. The Alpine security repositories are time-dependent, so the source commit alone cannot guarantee binary identity. Keep original and regenerated receipts separate.

## Qualify and demonstrate

Run local qualification on the actual node and current image. If 70 RPS fails, run the documented 60 RPS candidate in a new directory after investigating. The receipt must match the node UID, Order Service image ID and demo profile before the writer is enabled.

```bash
mkdir -p rehearsal
receipt="rehearsal/$(date -u +%Y%m%dT%H%M%SZ)-qualification"
scripts/demo.sh qualify "$receipt" 70
scripts/present.sh check
scripts/present.sh run "$receipt"
scripts/stop.sh
scripts/cleanup.sh "$DEMO_CONTEXT:predictive-autoscaling" # Optional confirmed demo removal.
```

Run `scripts/demo.sh html` separately for the loopback dashboard. Stage supporting images and the [recorded fallback](../15_MINUTE_DEMO.md#recorded-fallback) before relying on an offline venue. Qualification, the 30-minute stability run, Windows or WSL networking, standalone offline startup and a timed walkthrough remain open on the replacement laptop. [Checklist](../DEMO_CHECKLIST.md)

## Reproduce the academic exports

The Markdown sources and Mermaid diagrams are authoritative. Follow [export instructions](EXPORTS.md) to regenerate the committed report and deck on a clean environment.
