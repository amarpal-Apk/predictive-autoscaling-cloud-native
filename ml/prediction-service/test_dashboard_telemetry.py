import unittest
from unittest.mock import Mock, patch

from ml.dashboard_telemetry import DashboardTelemetry, pod_view


class DashboardTelemetryTests(unittest.TestCase):
    def test_pods_distinguish_ready_starting_and_unavailable(self):
        pod = {"metadata": {"name": "order-service-test"}, "status": {"phase": "Running"}}
        self.assertEqual(pod_view(pod)["state"], "starting")
        pod["status"]["containerStatuses"] = [{"started": True}]
        self.assertEqual(pod_view(pod)["state"], "unavailable")
        pod["status"]["conditions"] = [{"type": "Ready", "status": "True"}]
        self.assertEqual(pod_view(pod)["state"], "running")
        pod["metadata"]["deletionTimestamp"] = "2026-12-12T00:00:00Z"
        self.assertEqual(pod_view(pod)["detail"], "Terminating")
        del pod["metadata"]["deletionTimestamp"]
        pod["status"]["containerStatuses"] = [
            {"state": {"waiting": {"reason": "CrashLoopBackOff"}}}
        ]
        self.assertEqual(pod_view(pod)["state"], "unavailable")

    def test_pod_snapshot_distinguishes_empty_stale_and_failed(self):
        api = Mock(namespace="test")
        api.request.return_value = {"metadata": {}, "items": []}
        api.target_hpa.return_value = None
        dashboard = DashboardTelemetry(api)
        self.assertIsNone(dashboard.snapshot()["pods"])
        with patch("ml.dashboard_telemetry.monotonic", return_value=2):
            dashboard.refresh()
            self.assertEqual(dashboard.snapshot()["pods"], [])
        with patch("ml.dashboard_telemetry.monotonic", return_value=20):
            self.assertIsNone(dashboard.snapshot()["pods"])
        api.request.side_effect = OSError("unreachable")
        dashboard.refresh()
        self.assertIsNone(dashboard.snapshot()["pods"])

    def test_hpa_history_uses_scaling_timestamp_and_deduplicates(self):
        api = Mock(namespace="test")
        api.request.return_value = {"metadata": {}, "items": []}
        hpa = {"metadata": {"uid": "one"}, "status": {"desiredReplicas": 1}}
        api.target_hpa.return_value = hpa
        dashboard = DashboardTelemetry(api)
        dashboard.refresh()
        stamp = "2026-12-12T00:00:00Z"
        hpa["status"].update(lastScaleTime=stamp, desiredReplicas=2)
        dashboard.refresh()
        dashboard.refresh()
        event, = dashboard.snapshot()["hpa_events"]
        self.assertEqual((event["timestamp"], event["previous_replicas"], event["desired_replicas"]),
                         (stamp, 1, 2))
