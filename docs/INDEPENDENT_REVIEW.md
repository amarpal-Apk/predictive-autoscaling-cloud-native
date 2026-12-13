# Independent reviewer checklist

**Status: PENDING.** This checklist is for a human reviewer independent of the implementation and automated audit. Codex checks and successful CI are evidence for review. Human approval must come from the reviewer on the exact PR commit under consideration. [Draft PR #19](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/pull/19)

## Record your decision

| Field | Reviewer entry |
| --- | --- |
| Name, role and relationship to project | Pending |
| Reviewed PR head SHA and date | Pending |
| Decision | Pending. Record APPROVE or REQUEST CHANGES with reasons. |
| Scope and exceptions | Pending. Identify the exact image bundle, release scope and any unresolved concern. |
| Review link | Pending. Link the GitHub review or institutional approval record. |

## Technical review

- [ ] Confirm the checked-out PR head and diff. Check that the model, historical datasets and frozen limits remain intact. Use [the release manifest](RELEASE_MANIFEST.json) to distinguish the historical study, tested image source, guided script source and current documentation.
- [ ] Inspect the business REST and demo profiles. Verify PostgreSQL regression, database-free Hello World, Actuator metrics, readiness and dashboard evidence. [Hosted application validation](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49083330835)
- [ ] Trace FIXED, REACTIVE and PREDICTIVE ownership. Confirm writer revocation during mode switches, a namespaced Role limited to the Order Service scale subresource, and receipt matching against node and image. Check fail-closed behavior for stale metrics and mismatched receipts. [Switch script](../infrastructure/kubernetes/lightweight/switch-mode.sh) · [Guided failure tests](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49100149747/artifacts/16671166448)
- [ ] Confirm the request-rate feature window, frozen 30-second horizon, model version and current-rate guard. Check that the report distinguishes forecast-driven scale-down from the observed-rate guard used for first dynamic scale-ups. [Inference source](../ml/forecast_runtime.py) · [Evidence-to-claim map](academic/EVIDENCE_TO_CLAIM.md)
- [ ] Check application security scope and known limits. Verify loopback forwarding, ClusterIP exposure, scoped secrets and the point-in-time application scan. Supporting images and production hardening remain outside the scan result. Record any exception for a separate owner decision. [Final audit](FINAL_AUDIT_REPORT.md)
- [ ] Compare the archive digest, both image configuration IDs, both OCI manifest digests and the trained model checksum. Verify that the stage run loaded the original Step 21 archive. [Staging job](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49107260904)
- [ ] Verify cleanup scope and interruption recovery. Confirm that cleanup preserves unrelated resources and persistent data, and that failed or interrupted demo load returns to FIXED when Kubernetes remains reachable. [Cleanup script](../scripts/cleanup.sh) · [Step 22 results](15_MINUTE_DEMO.md#hosted-step-22-rehearsal-evidence)

## Academic and release review

- [ ] Read the report and presentation. Reconcile the matched-trial totals, 23% replica-seconds reduction, dynamic CPU trade-off and ramp-up error with the original data. Keep hosted research and rehearsal results separate from the physical laptop. [Academic evidence check](academic/check_evidence.py)
- [ ] Confirm the student's official full name, degree-awarding institution and submission term/date. Confirm any required institutional template or approval wording. Regenerate the academic exports after changes. [Export instructions](academic/EXPORTS.md)
- [ ] Verify retrieval from an approved durable private location and a separate offline backup. Check bytes against the pinned manifest after copying them back. Treat any Git tag, draft release or public release as a separate owner authorization. [Durable distribution](FINAL_HANDOFF.md#7-durable-distribution-and-owner-review)
- [ ] Before live readiness, verify the borrowed laptop's installation, node/image-specific qualification, 30-minute stability, offline operation and timed walkthrough using actual receipts. [Borrowed-laptop procedure](FINAL_HANDOFF.md)

Keep independent approval separate from release authorization. Record remaining gates as pending if their evidence is missing.
