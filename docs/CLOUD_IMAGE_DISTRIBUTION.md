# Step 27 cloud image distribution

## Recommended destination and approval

Use a **private GitHub companion repository** named `amarpal-Apk/predictive-autoscaling-cloud-native-demo-assets` and store the original archive and verification files as versioned release assets in that private repository. This keeps the software PR and original public repository separate from bundle access. The proposed destination did not resolve through the current integration on 2026-12-13. That does not prove the name is unused or establish any write permission. Verify the repository is private before uploading and again during retrieval.

| Option | Limits, access and retention | Decision |
| --- | --- | --- |
| Draft release on the existing public repository | GitHub permits up to 1,000 assets per release and requires each asset to be under 2 GiB, with no stated aggregate size or bandwidth limit. Draft access is restricted to users with push access. Publishing in the public repository would expose the release assets. Release assets do not use Actions artifact expiry. | Feasible while kept draft. A private companion repository gives stronger protection against accidental public publication. |
| Private GitHub Container Registry | Package visibility and grants must be configured separately. GitHub currently lists container image storage and bandwidth as free, subject to its terms and future billing changes. Private access and package retention must be confirmed. An OCI registry copy of the images does not automatically preserve the original Docker archive bytes, so storing the exact archive would need a separate compatible OCI artifact flow. | Defer. More setup than storing the verified archive directly. |
| Approved private cloud object storage | Depends on an owner-selected account, IAM policy, quota, lifecycle rules, readback access and storage or egress pricing. | No approved provider or bucket was supplied. |

The current staged download is about 147 MB and fits the documented per-asset limit. Expected incremental storage and transfer charge for the private GitHub release assets is **$0** under the documented limits. Any incremental private-repository Actions usage must remain within included runner minutes. Confirm the owner's plan and usage before using any paid resource. The existing public repository reports admin and push capability for the integration, but the Actions settings API returned HTTP 403 and there is no verified credential for the proposed private destination. A workflow's normal source-repository token does not authorize writes to a separate private repository.

[GitHub release limits](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases#storage-and-bandwidth-quotas) · [Draft visibility](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository) · [Registry access](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) · [Package billing](https://docs.github.com/en/billing/concepts/product-billing/github-packages)

**Authorization required.** Approve creation or use of the named private companion repository, and creation of version `mtech-demo-step21-v1` and its associated tag **in that private repository only**, with access limited to the owner and designated reviewers. Authorize upload of the unchanged Step 21 archive and its verification files and one fresh read-only GitHub Actions retrieval. If an appropriate private repository already exists, supply its exact name instead. No permission to create a tag or release in the public project repository is implied. Require zero incremental cost and stop if the account would incur charges.

## After authorization

1. Use the unchanged [Step 21 bundle](RELEASE_MANIFEST.json) and the checksum-verified Actions staging output. Keep the archive, image receipts, manifest, scan summary and SHA256SUMS unchanged.
2. Use a scoped credential with contents write permission in the approved destination to create the private repository release and upload the verified assets. Use a separate read-only credential for retrieval. Provision credentials through GitHub Secrets or the approved organization mechanism. Keep them out of logs and files.
3. Run a **fresh GitHub Actions job** that downloads from the retained private release using `gh release download mtech-demo-step21-v1 --repo <approved-private-repo> --dir "$RUNNER_TEMP/restored"`. Run `sha256sum -c SHA256SUMS` there and independently compare the archive to the checksum in the source repository manifest. Reuse the existing hosted image checks to verify platform, image config IDs, archive OCI manifest digests and the model hash from the loaded predictor.
4. Record the destination, release asset IDs, reader policy, run URL, checksums and retention policy. Then mark durable availability verified. Keep a separate offline copy using the [backup procedure](DURABLE_IMAGE_BACKUP.md).

Physical laptop activities are **DEFERRED** while the borrowed laptop is unavailable. Installation, capacity, stability, offline use and timed rehearsal remain **PENDING** validation.

## Observed Step 27 result

The read-only [staging rerun, attempt 2](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49107260904/attempts/2) fetched the original Step 21 archive on a hosted runner and passed SHA256, loaded image identity, recorded OCI digest, linux/amd64 and embedded-model checks. This is pre-storage verification. No persistent destination, release, tag, upload to durable storage or retrieval from such a store was created or performed.
