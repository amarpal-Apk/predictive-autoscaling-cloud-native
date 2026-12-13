# Final borrowed-laptop handoff

This is the operating guide for the isolated M.Tech demonstration. The [release manifest](RELEASE_MANIFEST.json) is the machine-readable identity record. The Step 21 bundle is the authoritative application image set. Borrowed-laptop readiness, independent approval and durable storage are still pending.

## 1. Choose and prepare the laptop

| Resource | Minimum planning threshold | Preferred |
| --- | --- | --- |
| CPU | x86-64 with two logical processors available to Linux | Four available logical processors |
| RAM | On WSL2, at least 4 GiB allocated and 1.5 GiB available inside Linux after boot. Check Windows headroom separately. | Host with 16 GiB physical RAM or more, initially allocate 6 GiB to WSL2 |
| Disk | Keep 5 GiB free in the checkout filesystem and inspect the K3s data volume separately | At least 15 GiB free on the disk holding WSL and K3s |

These are planning and preflight thresholds. The actual laptop must pass qualification. Avoid concurrent Docker Desktop Kubernetes and Compose loads during the demo. Leave existing volumes and databases intact. Use Ubuntu with systemd and cgroup v2, or Ubuntu on Windows 11 WSL2. Check `wsl --version` and `wsl -l -v` in PowerShell. Check `systemctl is-system-running` and `stat -fc %T /sys/fs/cgroup` in Ubuntu. Install missing Git, GitHub CLI (gh), curl, jq, Python 3, unzip and kubectl through the approved package sources. Bash, GNU Coreutils and util-linux provide the standard script tools.

## 2. Checkout and establish a dedicated single node

```bash
git clone --branch fix/final-audit-closure https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native.git
cd predictive-autoscaling-cloud-native
git switch --detach d6392b43fb2fba7e4e0a91815bf82e099b96491e
```

This pin includes the tested guided scripts and the initial release manifest. An approved final release may supply the matching owner-created tag described below. Run the following **only on a fresh dedicated Ubuntu server**, after completing the WSL2/systemd checks if applicable. If K3s or its configuration already exists, inspect that cluster and use the [existing-server procedure](DEMO_GUIDE.md#prepare-the-laptop-before-the-session). [Official pinned K3s release](https://github.com/k3s-io/k3s/releases/tag/v1.35.11%2Bk3s1)

```bash
(
  set -euo pipefail
  command -v k3s >/dev/null && { echo "Existing K3s detected. Inspect it before continuing."; exit 1; }
  sudo test ! -e /etc/rancher/k3s/config.yaml
  sudo install -d -m 0755 /etc/rancher/k3s
  printf 'disable:\n  - traefik\n  - servicelb\n' | sudo tee /etc/rancher/k3s/config.yaml >/dev/null
  installer=$(mktemp)
  trap 'rm -f "$installer"' EXIT
  curl -fsSL https://get.k3s.io -o "$installer"
  sudo env INSTALL_K3S_VERSION='v1.35.11+k3s1' sh "$installer"
)
```

Retain the packaged Metrics Server. On the dedicated node, start K3s and prepare a private kubeconfig in the same Ubuntu terminal:

```bash
sudo systemctl start k3s
install -d -m 700 "$HOME/.kube"
if [[ ! -e "$HOME/.kube/k3s-demo.yaml" ]]; then
  sudo install -o "$(id -un)" -g "$(id -gn)" -m 600 \
    /etc/rancher/k3s/k3s.yaml "$HOME/.kube/k3s-demo.yaml"
fi
```

Select the exact dedicated cluster context. The installation does not authorize using an unrelated cluster.

```bash
export KUBECONFIG="$HOME/.kube/k3s-demo.yaml"
kubectl config get-contexts
export DEMO_CONTEXT=default  # Replace with the exact current dedicated context.
export DEMO_RUNTIME=k3s
kubectl get nodes -o wide
kubectl -n kube-system rollout status deploy/metrics-server --timeout=120s
scripts/setup.sh
```

## 3. Download, verify and import the application images

Authenticate the GitHub CLI as a permitted repository reader. The original [verified Actions artifact](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49083330835/artifacts/16662733552) expires on **2027-03-13 07:44:04 UTC**. Follow the same integrity check when using a trusted offline copy.

```bash
bundle_dir="$HOME/demo-images/49083330835-1"
mkdir -p "$bundle_dir"
gh run download 49083330835 --repo amarpal-Apk/predictive-autoscaling-cloud-native \
  --name lightweight-images-49083330835-1 --dir "$bundle_dir"
(
  set -euo pipefail
  cd "$bundle_dir"
  test "$(cat lightweight-images.commit)" = c32ff18b0357785e52ff64c9e6d3e94beec22702
  printf '%s  %s\n' 3d224f0dca2b57f5b177b1b7c5583d7ff22641ee5fe73bb0d16477395e7cded3 lightweight-images.tar.gz | sha256sum -c
  gzip -dc lightweight-images.tar.gz | sudo k3s ctr -n k8s.io images import -
)
export DEMO_IMAGE_RECEIPT="$bundle_dir/lightweight-images.ids"
```

After installation, pre-pull the supporting deployment images while connected. Pull Grafana only if you plan to show it. PostgreSQL is optional for the business API profile and is unnecessary for the database-free demo. Packaged K3s images, including Metrics Server, must also be available before disconnecting. Use the [official K3s air-gap guide](https://docs.k3s.io/installation/airgap) if the cluster itself will be installed offline.

```bash
sudo k3s ctr -n k8s.io images pull docker.io/prom/prometheus:v3.5.0
sudo k3s ctr -n k8s.io images pull docker.io/grafana/k6:0.57.0
sudo k3s ctr -n k8s.io images pull docker.io/grafana/grafana:12.1.1 # Optional
sudo k3s ctr -n k8s.io images ls
```

Save a private offline copy of the verified application archive, its receipts, supporting images or an already-populated K3s node, the checkout, academic exports and [recorded fallback](15_MINUTE_DEMO.md#recorded-fallback). Keep copied credentials separate from rehearsal evidence.

## 4. Start and inspect the application

```bash
scripts/start.sh                # Add --grafana only if planned.
scripts/status.sh
ns=predictive-autoscaling
kubectl -n "$ns" get --raw "/api/v1/namespaces/$ns/services/order-service:8080/proxy/api/hello"
```

Expect both running image IDs to match the receipt, a healthy predictor after initial scrapes and `Hello World!`. In another shell with the same kubeconfig and context environment, run `scripts/demo.sh html`, then open `http://127.0.0.1:8090/dashboard`. Optional Grafana uses `scripts/demo.sh grafana` and `http://127.0.0.1:3000`. Keep both forwards on loopback.

## 5. Qualify capacity and complete the local 30-minute stability gate

Use the exact images, supporting services and laptop settings planned for the demo. Try 70 RPS using a fresh output folder. If it fails, retain evidence, investigate, and run a fresh 60 RPS candidate. The 30-minute harness qualifies capacity before switching to PREDICTIVE. Its receipt contains the node UID, actual image and demo profile. Use the same run directory for the timed demo only after the stability review passes.

```bash
mkdir -p rehearsal
root=infrastructure/kubernetes/lightweight/demo
run="rehearsal/$(date -u +%Y%m%dT%H%M%SZ)-borrowed-laptop"
capacity=70
(
  rc=0
  python3 "$root/soak.py" "$run" --capacity "$capacity" --minutes 30 || rc=$?
  if (( rc == 0 )); then
    python3 "$root/review.py" "$run" --without-grafana || rc=$?
  fi
  kubectl get events -A --field-selector type=Warning -o json >"$run/warnings.json" || rc=1
  scripts/stop.sh >"$run/recovery.log" 2>&1 || rc=1
  printf '%s\n' "$rc" >"$run/exit-status.txt"
  exit "$rc"
)
```

When Grafana is running, omit `--without-grafana` so the review includes it. Inspect `review.json`, the Ready sequence, latency, throttling, telemetry availability, warnings and exit status. Measure Windows/Linux memory and confirm browser refresh and forwarding during scaling. A receipt from hosted Kind does not match the borrowed laptop. [Stability inputs and gates](DEMO_GUIDE.md#laptop-qualification-and-30-minute-stability-rehearsal)

## 6. Rehearse the presentation and offline recovery

```bash
scripts/present.sh check
scripts/present.sh run "$run"
scripts/stop.sh
kubectl -n predictive-autoscaling get deploy/order-service
kubectl -n predictive-autoscaling get hpa,job
```

Follow the exact [15-minute runbook](15_MINUTE_DEMO.md) and [checklist](DEMO_CHECKLIST.md). Run a timed rehearsal. Then repeat setup and live preflight on the pre-staged machine with network access disabled. Use **Recorded hosted Kind results — not live** if any gate fails at the venue. Close the dashboard forwards with Ctrl+C. Optional confirmed removal uses `scripts/cleanup.sh "$DEMO_CONTEXT:predictive-autoscaling"` on the dedicated context. It retains the namespace, unrelated objects and persistent data. [Troubleshooting](TROUBLESHOOTING.md#presentation-recovery)

Save the image receipts, resource readings, qualification, stability review, Kubernetes warnings, browser screenshots, status samples, guided-run logs, exit codes and timed rehearsal notes under unique UTC directories. Record OS, WSL and K3s versions. Keep failures as evidence. Do not archive kubeconfig, tokens, passwords or Secrets.

## 7. Durable distribution and owner review

See the [Step 27 private distribution recommendation](CLOUD_IMAGE_DISTRIBUTION.md). The owner authorized the private companion destination in Step 27B. Distribution is blocked on verification of destination access and zero-cost execution. Laptop work is deferred and its validation gates remain pending.

Use the [private backup and independent retrieval procedure](DURABLE_IMAGE_BACKUP.md) to verify both retained copies.

**Current state.** [Read-only staging run 49107260904](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49107260904) passed and produced [artifact 16673292732](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49107260904/artifacts/16673292732), expiring **2027-01-12 12:04:48 UTC**. It verified the original archive SHA256, loaded image IDs, OCI digests, Linux/amd64 platform, the embedded model and the checked-in scan receipt. The stage is a short-lived Actions artifact. No durable archive, Git tag, draft release, public publication or risk acceptance has been created. The proposed tag `mtech-demo-step21-v1` should point to the explicitly reviewed handoff commit, which contains the verified scripts and this manifest. The image build remains separately identified as `c32ff18b0357785e52ff64c9e6d3e94beec22702`.

After explicit approval to create a **draft** release, download the verified staging artifact into a private directory. Compare its archive digest and IDs against the checked-in manifest and verify `SHA256SUMS`. An authorized owner may run the following commands after setting `reviewed_commit` to the independently approved, already-pushed handoff commit. The created draft remains unpublished. Public publication of this public repository's image assets requires separate authorization.

```bash
stage_dir="$HOME/demo-release-staging-49107260904-1"
gh run download 49107260904 --repo amarpal-Apk/predictive-autoscaling-cloud-native \
  --name demo-release-staging-49107260904-1 --dir "$stage_dir"
(
  set -euo pipefail
  cd "$stage_dir"
  sha256sum -c SHA256SUMS
  printf '%s  %s\n' 3d224f0dca2b57f5b177b1b7c5583d7ff22641ee5fe73bb0d16477395e7cded3 lightweight-images.tar.gz | sha256sum -c
) || exit 1
: "${reviewed_commit:?Set reviewed_commit to the independently approved handoff commit}"
tag=mtech-demo-step21-v1
# Check that the planned tag is unused before creating the authorized draft.
remote_tag=$(git ls-remote --tags origin "refs/tags/$tag") || exit 1
[[ -z $remote_tag ]] || { printf 'The proposed tag already exists. Inspect it before proceeding.\n' >&2; exit 1; }
gh release create "$tag" --repo amarpal-Apk/predictive-autoscaling-cloud-native \
  --target "$reviewed_commit" --draft --title "M.Tech isolated demo $tag" \
  --notes "Verified Step 21 image archive. Reviewed handoff commit: $reviewed_commit. Image build source: c32ff18b0357785e52ff64c9e6d3e94beec22702." \
  "$stage_dir/lightweight-images.tar.gz" "$stage_dir/SHA256SUMS" \
  "$stage_dir/lightweight-images.commit" "$stage_dir/lightweight-images.ids" \
  "$stage_dir/lightweight-images.versioned.ids" "$stage_dir/lightweight-images.sha256" \
  "$stage_dir/lightweight-images.oci.json" "$stage_dir/lightweight-images.runtime" \
  "$stage_dir/RELEASE_MANIFEST.json" "$stage_dir/security-summary.json"
```

An approved private file store is also suitable and avoids requiring any GitHub release. To prepare a second offline copy, first verify the downloaded staging directory as above. Set `private_backup_dir` to an existing approved mounted storage location and create a dedicated new directory:

```bash
(
  set -euo pipefail
  : "${private_backup_dir:?Set this to the approved private storage path}"
  test -d "$private_backup_dir"
  backup="$private_backup_dir/mtech-demo-step21-v1"
  mkdir -m 700 -- "$backup"
  cp -- "$stage_dir"/lightweight-images.* "$stage_dir"/RELEASE_MANIFEST.json \
    "$stage_dir"/security-summary.json "$stage_dir"/SHA256SUMS "$backup/"
  cd "$backup"
  sha256sum -c SHA256SUMS
)
```

Record the private location and verification date in the owner receipt, without exposing repository tokens or node credentials. Test restoration from the approved durable copy on a fresh authorized machine using the archive/import commands above. Keep a second private offline copy. Mark durable availability PASS only after a verified retrieval from the retained location.

## 8. Gate checklist

| Gate | Status | Owner review item |
| --- | --- | --- |
| Frozen implementation, model and historical evidence | PASS | Confirm the manifest and original evidence scopes. |
| Hosted application security scan and regression | PASS | Review the point-in-time Step 21 result and supporting-image limitations. |
| Hosted guided demo and interruption recovery | PASS | Review Step 22 receipts and recorded fallback. |
| Academic structure, reproducibility and exports | PASS | Confirm institution-specific requirements separately. |
| Independent reviewer approval | PENDING | Complete the [independent reviewer checklist](INDEPENDENT_REVIEW.md) against the exact PR head. |
| Borrowed-laptop installation | PENDING | Verify WSL2 or Ubuntu, K3s, disk, memory and one Ready node. |
| Borrowed-laptop capacity qualification | PENDING | Record a receipt for the actual node and image. |
| Borrowed-laptop 30-minute stability | PENDING | Keep local logs and a passing review. |
| Timed borrowed-laptop rehearsal | PENDING | Exercise the 15-minute sequence and fallback. |
| Borrowed-laptop offline test | PENDING | Verify offline startup and presentation assets. |
| Durable image availability | PENDING | Approve a private retained copy or draft release and verify retrieval. |
| Academic title-page confirmation | PENDING | Confirm full name, institution, submission term/date and any template. Then update [the report source](academic/FINAL_PROJECT_REPORT.md) and regenerate [the exports](academic/EXPORTS.md). |
| Public or production deployment | NOT APPLICABLE | The release scope is an isolated academic demonstration. |

Keep PR #19 draft until the owner decides otherwise. No formal residual risk has been accepted. Supporting images were outside the reported scan, the Pod Security and network isolation gaps remain documented, readiness can exceed the 30-second horizon and anticipatory scale-up was not demonstrated. The historical study reports workload-dependent effects, and the hosted results do not qualify a replacement laptop. [Security audit](FINAL_AUDIT_REPORT.md#step-21-container-hardening) · [Research results](EXPERIMENT_RESULTS.md)
