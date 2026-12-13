# Durable image backup preparation

Keep the Step 21 image bundle identified by the [release manifest](RELEASE_MANIFEST.json). The two available Actions artifacts are temporary. Neither is evidence of retention in an approved durable store.

| Artifact | Expiration UTC | Purpose |
| --- | --- | --- |
| [Original Step 21 image bundle, 16662733552](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49083330835/artifacts/16662733552) | 2027-03-13 07:44:04 | Verified original image archive and build receipts |
| [Step 24 staging bundle, 16673292732](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49107260904/artifacts/16673292732) | 2027-01-12 12:04:48 | Same image archive, with SHA256SUMS, release manifest and scan summary |

## 1. Retrieve and verify a private staging copy

Run from the audited repository checkout on an authorized machine. Use an authenticated GitHub CLI and a private directory on that machine.

```bash
umask 077
stage_dir=$(mktemp -d "${TMPDIR:-/tmp}/mtech-stage.XXXXXXXX")
gh run download 49107260904 --repo amarpal-Apk/predictive-autoscaling-cloud-native \
  --name demo-release-staging-49107260904-1 --dir "$stage_dir"
```

Use the checked-in manifest as a separate trust anchor. The same verifier applies after durable retrieval.

```bash
manifest="$PWD/docs/RELEASE_MANIFEST.json"
verify_bundle() (
  set -euo pipefail
  cd "$1"
  cmp "$manifest" RELEASE_MANIFEST.json
  sha256sum -c SHA256SUMS
  printf '%s  %s\n' "$(jq -er '.bundle.archive_sha256' "$manifest")" lightweight-images.tar.gz | sha256sum -c
)
verify_bundle "$stage_dir"
```

If staging expires, recover from a verified private copy first. While the original artifact is available, the existing [read-only staging workflow](../.github/workflows/release-handoff.yml) can re-stage its exact bytes. If both copies have expired and no retained backup exists, report the original bundle unavailable. A rebuilt bundle needs new identity, scan and test receipts.

## 2. Copy to an approved private location and separate offline medium

Obtain the owner's approval for the destination and access policy. Mount the private store and a separate encrypted offline medium. Set `approved_private_mount` and `approved_offline_mount` to those existing directories. Confirm that they refer to different storage devices or services. Use versioned directories and keep them write-protected after verification. Do not add credentials or kubeconfig to either bundle.

```bash
(
  set -euo pipefail
  umask 077
  : "${approved_private_mount:?Set the approved private destination}"
  : "${approved_offline_mount:?Set the approved offline destination}"
  test -d "$approved_private_mount"
  test -d "$approved_offline_mount"
  test "$(realpath "$approved_private_mount")" != "$(realpath "$approved_offline_mount")"
  verify_bundle "$stage_dir"
  for parent in "$approved_private_mount" "$approved_offline_mount"; do
    target="$parent/mtech-demo-step21-v1"
    mkdir -m 700 -- "$target"
    cp -- "$stage_dir"/lightweight-images.* "$stage_dir"/RELEASE_MANIFEST.json \
      "$stage_dir"/security-summary.json "$stage_dir"/SHA256SUMS "$target/"
    verify_bundle "$target"
  done
)
```

After verification, disconnect and retain the offline medium separately. Also retain the pinned checkout, academic exports and recorded fallback. For offline laptop operation, stage the supporting and packaged K3s images on that laptop before disconnecting. [Laptop handoff](FINAL_HANDOFF.md#3-download-verify-and-import-the-application-images)

## 3. Verify retrieval independently

On a fresh authorized machine, use the same pinned manifest and `verify_bundle` function from section 1. Mount the approved private store and copy its retained files to a new private temporary directory. Repeat separately with the offline medium.

```bash
(
  set -euo pipefail
  umask 077
  : "${approved_private_mount:?Mount the approved retained store first}"
  retained="$approved_private_mount/mtech-demo-step21-v1"
  restored=$(mktemp -d "${TMPDIR:-/tmp}/mtech-restore.XXXXXXXX")
  cp -- "$retained"/lightweight-images.* "$retained"/RELEASE_MANIFEST.json \
    "$retained"/security-summary.json "$retained"/SHA256SUMS "$restored/"
  verify_bundle "$restored"
  printf 'Verified restored copy: %s\n' "$restored"
)
```

Record the operator, UTC time, private location reference, medium, archive SHA256 and verification exit result. Mark durable availability PASS only after verified retrieval from the approved retained store. A successful temporary Actions download alone leaves the gate pending.

## 4. Draft release commands for separate approval

The proposed tag is `mtech-demo-step21-v1`. Use the exact [draft release command and tag guard](FINAL_HANDOFF.md#7-durable-distribution-and-owner-review) only after explicit authorization. Before running that command, set `stage_dir` to the separately verified directory and `reviewed_commit` to the approved handoff SHA. A draft procedure and approval to use private storage do not authorize publishing assets in this public repository.
