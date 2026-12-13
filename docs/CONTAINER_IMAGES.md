# Prebuilt container handoff

Use the [Step 21 hardened bundle](#step-21-hardened-bundle) for new isolated demo qualification. Earlier bundles below are retained as historical evidence.

Use these application images only in an isolated local demonstration environment until security remediation or formal risk acceptance. Keep Kubernetes services internal and dashboard forwarding on loopback. The earlier Step 17 and Step 19 Order Service contains Spring Web MVC 6.2.19 and matches two critical advisories, CVE-2026-47890 (GHSA-j9f9-w8pj-32f8) and CVE-2026-47884 (GHSA-pc63-qcmh-9cmg). See the [dependency advisory report](DEPENDENCY_ADVISORY_TRIAGE.md).

## Validated release bundle

The [Lightweight Kubernetes run 49066634159](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159), attempt 1, passed image build, reactive, regression and dashboard at source commit `9837912e3e098943edd6b6014f6b25bcec8c70eb`. Its [release artifact](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159/artifacts/16655962407) is `lightweight-images-49066634159-1`, ID `16655962407`. GitHub reports it active as of 2026-12-13 and expiring at **2027-03-13 04:26:52 UTC**.

GitHub ZIP SHA256 is `805d0d586f409eb9fb1dc215522b9558221db4d23188d07efb258992b6f1865e`. The inner `lightweight-images.tar.gz` SHA256 is `08d6e549ac353fe35df191569aa6071d8581e2c6058b39b50030e65c13de7f61`. The ZIP supplies `lightweight-images.tar.gz`, `lightweight-images.sha256` and `lightweight-images.ids`. The archived research bundles preserve the original experimental images.

Both checksums returned `OK` in a separate [hosted artifact verification job](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49068849484/job/150937448736). It downloaded the original artifact, hashed both image configs, verified the contents and imported the archive into containerd's `k8s.io` namespace.

| Local tag | Platform | Configuration ID | Imported OCI manifest digest |
| --- | --- | --- | --- |
| `order-service:lightweight` | `linux/amd64` | `sha256:1c6a1987f43bef6d0ac4ed4f26c4866546ad57cfd80d0f2be9bce0a556797aa6` | `sha256:ab156f1d54c00039a54fdd823f8cae3f870478aba75c906623dca02dde989038` |
| `prediction-service:lightweight` | `linux/amd64` | `sha256:8454a9b27c4afc4be20c452945982731d3267c1b0fda04d5201d25a4301d721e` | `sha256:bf55ff33effacec6240ac1193219a7d7d4cd85ece8b5d3ae866d613614f10719` |

The Order Service JAR ships Spring Boot **3.5.16**, Spring Web MVC **6.2.19**, Jackson Core and Databind **2.21.7**, PostgreSQL JDBC **42.7.12** and Tomcat Embed Core **10.1.59**. The historical Boot 3.5.0 library was absent. The predictor's `/app/model.json` matched the [existing trained model](../experiments/results/hello-linear-20261211T111143Z/model.json) byte-for-byte. Its SHA256 is `247374aa495074d4753907a533650f6fc9b0b47852be03c533ae0da4dccbed15`.

## Download, verify and import

Sign in to GitHub and download the release ZIP from the artifact link above. Move it onto the WSL filesystem. For example, from PowerShell after a browser download:

```powershell
wsl --list --verbose
$distro = 'Ubuntu' # Use your distribution's exact name.
wsl -d $distro -- bash -lc 'mkdir -p ~/demo-images/49066634159-1'
$destination = (wsl -d $distro -- bash -lc 'wslpath -w ~/demo-images/49066634159-1').Trim()
Copy-Item "$env:USERPROFILE\Downloads\lightweight-images-49066634159-1.zip" $destination
wsl -d $distro
```

Alternatively, download the original ZIP directly in WSL using authenticated GitHub CLI:

```bash
mkdir -p "$HOME/demo-images/49066634159-1"
cd "$HOME/demo-images/49066634159-1"
gh auth status
gh api repos/amarpal-Apk/predictive-autoscaling-cloud-native/actions/artifacts/16655962407/zip \
  > lightweight-images-49066634159-1.zip
```

In WSL after starting K3s, run:

```bash
(
  set -euo pipefail
  cd "$HOME/demo-images/49066634159-1"
  printf '%s  %s\n' \
    805d0d586f409eb9fb1dc215522b9558221db4d23188d07efb258992b6f1865e \
    lightweight-images-49066634159-1.zip | sha256sum -c
  unzip -o lightweight-images-49066634159-1.zip
  sha256sum -c lightweight-images.sha256
  gzip -dc lightweight-images.tar.gz | sudo k3s ctr -n k8s.io images import -
  while read -r tag expected; do
    ref="docker.io/library/$tag"
    actual=$(sudo k3s crictl inspecti "$ref" | jq -er '.status.id')
    test "$actual" = "$expected"
    printf '%s %s\n' "$ref" "$actual"
  done < lightweight-images.ids
)
```

Prometheus, k6 and optional Grafana use public versioned images. If preparing for limited demo-day connectivity, pull them after starting K3s:

```bash
sudo k3s ctr -n k8s.io images pull docker.io/prom/prometheus:v3.5.0
sudo k3s ctr -n k8s.io images pull docker.io/grafana/k6:0.57.0
sudo k3s ctr -n k8s.io images pull docker.io/grafana/grafana:12.1.1 # Optional
```

## Deploy and confirm the running images

Use the PR #19 checkout and your dedicated demo kubeconfig as documented in the [demo guide](DEMO_GUIDE.md). Both Deployments use local `:lightweight` aliases with `IfNotPresent`. From the repo root:

```bash
demo=infrastructure/kubernetes/lightweight/demo
bash "$demo/demo.sh" deploy
# Run this restart only when replacing an older bundle in an existing demo stack.
# kubectl -n predictive-autoscaling rollout restart deploy/order-service deploy/prediction-service
```

Compare each Deployment reference and each Ready pod's image against the verified receipt:

```bash
(
  set -euo pipefail
  namespace=predictive-autoscaling
  cd "$HOME/demo-images/49066634159-1"
  while read -r tag expected; do
    deployment=${tag%:*}
    kubectl -n "$namespace" rollout status "deploy/$deployment" --timeout=180s
    kubectl -n "$namespace" get "deploy/$deployment" -o json |
      jq -e --arg tag "$tag" '.spec.template.spec.containers | any(.image == $tag and .imagePullPolicy == "IfNotPresent")'
    kubectl -n "$namespace" get pods -l "app=$deployment" -o json |
      jq -er --arg name "$deployment" '
        [.items[] | select(.metadata.deletionTimestamp == null)] |
        select(length > 0) |
        map([.status.containerStatuses[]? | select(.name == $name)]) |
        select(all(.[]; length == 1 and .[0].ready and .[0].imageID != "")) |
        .[][0].imageID' |
      while read -r runtime_ref; do
        runtime_ref=${runtime_ref#*://}
        actual=$(sudo k3s crictl inspecti "$runtime_ref" | jq -er '.status.id')
        test "$actual" = "$expected"
        printf '%s %s\n' "$deployment" "$actual"
      done
  done < lightweight-images.ids
)
```

The receipt uses image **configuration IDs**. Containerd image listings and Kubernetes status can display **manifest digests** instead. Resolving the runtime reference through CRI lets you compare configuration IDs.

## If the artifact expires

Rerun the original [Lightweight Kubernetes workflow](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159) at its tested revision. An authorized repo operator can use `gh run rerun 49066634159 --repo amarpal-Apk/predictive-autoscaling-cloud-native` while reruns are available. After GitHub's rerun window closes, create a temporary remote verification branch at the full source SHA above and dispatch `.github/workflows/lightweight-kubernetes.yml` on that ref. Require a successful full run and record the regenerated bundle's new artifact ID, ZIP and archive SHA256 values and image IDs before use. A rebuild can produce different digests. The laptop only imports prebuilt images.

The hosted checks do not qualify laptop capacity or demo stability. Continue with Step 18 environment setup, the local capacity gate, the 30-minute stability run and the timed 15-minute rehearsal.

## Durable distribution for portable deployments

The Lightweight Kubernetes workflow now saves each application under both its runtime alias and a `git-<40-character-source-commit>` tag. The bundle includes `lightweight-images.commit`, `lightweight-images.versioned.ids`, the runtime alias digest receipt and the archive SHA256. The prediction image uses the existing trained model. Use the checksum and both configuration-ID receipts to establish identity. A matching source tag alone does not establish identical bytes after a rebuild.

The [Step 19 portable test](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49075613174/job/150959381583) verified the archive checksum, both versioned tags and the running application IDs from artifact [16659891605](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49075613174/artifacts/16659891605), built from `8582c2605e7956e381ddcff7870fefc294688573`. The Order Service configuration ID is unchanged from Step 17. The predictor configuration ID is `sha256:2deb9c4c701af597d8a701388433fdf7f1e1436c560f89affd8b55c8f3874678`. GitHub reports the download ZIP SHA256 as `f78658c1001a13348a5462a8c310e0d70d17b29a3606b9f0013ff987eeb73676`; the portable job checked the extracted archive against its receipt.

To use the Step 19 bundle on an isolated K3s node, start K3s first and run these commands in Ubuntu:

```bash
(
  set -euo pipefail
  bundle_dir="$HOME/demo-images/49075613174-1"
  mkdir -p "$bundle_dir"
  gh run download 49075613174 --repo amarpal-Apk/predictive-autoscaling-cloud-native \
    --name lightweight-images-49075613174-1 --dir "$bundle_dir"
  cd "$bundle_dir"
  test "$(cat lightweight-images.commit)" = 8582c2605e7956e381ddcff7870fefc294688573
  sha256sum -c lightweight-images.sha256
  gzip -dc lightweight-images.tar.gz | sudo k3s ctr -n k8s.io images import -
)
export DEMO_IMAGE_RECEIPT="$HOME/demo-images/49075613174-1/lightweight-images.ids"
```

After explicit owner approval, retain a **validated** bundle as assets of a versioned draft GitHub Release. Use authenticated GitHub CLI with repository contents write access. Keep the release in draft until the owner approves publication and access. A public repository's published release assets are public. Use a private repository when teams need restricted downloads. No package or release publication is part of Step 19.

```bash
# In the extracted directory of the selected successful hosted bundle.
sha256sum -c lightweight-images.sha256
commit=$(cat lightweight-images.commit)
version="demo-git-$commit"
gh release create "$version" --repo amarpal-Apk/predictive-autoscaling-cloud-native \
  --target "$commit" --draft --title "Isolated demo $commit" \
  --notes "Checksum-verified prebuilt demo bundle. Spring MVC advisory disposition remains open." \
  lightweight-images.tar.gz lightweight-images.sha256 lightweight-images.ids \
  lightweight-images.versioned.ids lightweight-images.commit
```

For private or draft assets use `gh auth login` with authorized repository access, then `gh release download "$version" --repo amarpal-Apk/predictive-autoscaling-cloud-native --dir "$bundle_dir"`. Offline, copy those five files from the trusted source, verify the inner archive SHA256, and follow the containerd import and receipt checks above. For a release download, start at the inner archive check because the files are individual release assets. Keep the tested source commit and bundle identity together in the rehearsal evidence.

## Step 20 Spring MVC remediation bundle

The [Step 20 workflow](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49080878721) built `lightweight-images-49080878721-1` at source `59917559294d4b111440d3b50bd30057534ebd9c`. For review or isolated demo qualification, use [artifact 16662431447](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49080878721/artifacts/16662431447). GitHub lists expiration at **2027-03-13 07:15:53 UTC**. The ZIP digest recorded by GitHub is `sha256:80df48df126519f0f764712c19a60149e8b2e57db86e5ee995d4f0c7b855248f`. The inner archive SHA256, verified by the scan job, is `6827e2161209efa0906cf0e01362b8e2daee6d309c4e5ab7d401defe313b13cd`.

| Runtime alias | Platform | Configuration ID |
| --- | --- | --- |
| `order-service:lightweight` | `linux/amd64` | `sha256:c69e29cd2b390919b92483d0f1482305d91aafbc2ad844ac2c18fa30909d96e7` |
| `prediction-service:lightweight` | `linux/amd64` | `sha256:1811770c20da557c6f94bcdcb3fc170c808f2a4050b13be69749233b0c8de159` |

Both also carry the `git-59917559294d4b111440d3b50bd30057534ebd9c` tag inside the bundle. Use the download and import commands below on a dedicated K3s node. Pass this bundle's absolute `lightweight-images.ids` path as `DEMO_IMAGE_RECEIPT`. Requalify single-replica capacity, repeat the 30-minute stability gate and rehearse on the target laptop with the new Order Service image. Existing node/image receipts and research bundles retain their original identities.

```bash
(
  set -euo pipefail
  bundle_dir="$HOME/demo-images/49080878721-1"
  mkdir -p "$bundle_dir"
  gh run download 49080878721 --repo amarpal-Apk/predictive-autoscaling-cloud-native \
    --name lightweight-images-49080878721-1 --dir "$bundle_dir"
  cd "$bundle_dir"
  test "$(cat lightweight-images.commit)" = 59917559294d4b111440d3b50bd30057534ebd9c
  printf '%s  %s\n' 6827e2161209efa0906cf0e01362b8e2daee6d309c4e5ab7d401defe313b13cd \
    lightweight-images.tar.gz | sha256sum -c
  gzip -dc lightweight-images.tar.gz | sudo k3s ctr -n k8s.io images import -
)
export DEMO_IMAGE_RECEIPT="$HOME/demo-images/49080878721-1/lightweight-images.ids"
```

This image updates Spring MVC to 7.0.11 and fixes CVE-2026-47890 and CVE-2026-47884. The scan recorded six distinct high-severity Alpine CVEs in Order Service. Keep this bundle isolated while those findings and operational hardening remain open. The earlier Step 17 and Step 19 artifacts still contain affected Spring MVC versions. [Advisory disposition](DEPENDENCY_ADVISORY_TRIAGE.md#step-20-disposition--2026-12-13) · [Image scan and receipts](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49080878721/artifacts/16662451593)


## Step 21 hardened bundle

Download [artifact 16662733552](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49083330835/artifacts/16662733552), named `lightweight-images-49083330835-1`, from source `c32ff18b0357785e52ff64c9e6d3e94beec22702`. GitHub records ZIP SHA256 `433a35c8ef912b434cda3d1e45d498e751d5fce64567e36f497ca4764d4ce2a3` and expiration on **2027-03-13 07:44:04 UTC**. The portable release procedure above also describes how to retain an approved draft release bundle offline.

| Runtime alias | Configuration ID | Docker archive OCI manifest digest |
| --- | --- | --- |
| `order-service:lightweight` | `sha256:ac0bc3afef9d7145a513fa424360328c78de4e89f9abf51894ea6bfabe6c5cf7` | `sha256:b7644e7550a9225cbd497c5f99834bc6f4de1a880211288ee1a351f125ae6993` |
| `prediction-service:lightweight` | `sha256:e276db09e4548a4dfd45e9bcc035e7fc4d0351672d7708b3f5fea4dc37e9677f` | `sha256:6a664dc7c2ae864fb74054759de85c844312c1a32ab8f6d7bd01c7457e0996c7` |

Both are `linux/amd64` and include `git-c32ff18b0357785e52ff64c9e6d3e94beec22702` tags. The inner archive digest below was independently checked by the hosted scan job. Follow the [quick start](QUICK_START.md) for context setup and repeat qualification on the actual replacement laptop.

```bash
(
  set -euo pipefail
  bundle_dir="$HOME/demo-images/49083330835-1"
  mkdir -p "$bundle_dir"
  gh run download 49083330835 --repo amarpal-Apk/predictive-autoscaling-cloud-native \
    --name lightweight-images-49083330835-1 --dir "$bundle_dir"
  cd "$bundle_dir"
  test "$(cat lightweight-images.commit)" = c32ff18b0357785e52ff64c9e6d3e94beec22702
  printf '%s  %s\n' 3d224f0dca2b57f5b177b1b7c5583d7ff22641ee5fe73bb0d16477395e7cded3 \
    lightweight-images.tar.gz | sha256sum -c
  gzip -dc lightweight-images.tar.gz | sudo k3s ctr -n k8s.io images import -
)
export DEMO_IMAGE_RECEIPT="$HOME/demo-images/49083330835-1/lightweight-images.ids"
```

The built application images passed the no-critical-or-high policy and returned zero findings at all severities in the recorded Trivy scan. The approval and deployment restrictions described in the [Step 21 validation record](STEP_21_VALIDATION.md) still apply. Historical artifact checksums and capacities remain bound to their original image identities.
