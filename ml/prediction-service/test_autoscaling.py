import unittest
from dataclasses import replace
from unittest.mock import Mock

from ml.autoscaling import Controller, Kubernetes, ReplicaState, Settings, prometheus_metrics


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.api = Mock(spec=Kubernetes)
        self.api.replicas.return_value = ReplicaState(1, 1, 1, True, "123")
        self.api.has_hpa.return_value = False
        self.controller = Controller(Settings(mode="live", evidence="measured-run"), self.api,
                                     clock=lambda: self.now)
        self.now = 60

    def tick(self, current=20, forecast=80, ready=1, fresh=True, stamp=None):
        self.controller.evaluate(lambda: {
            "metrics_fresh": fresh, "scraped_replicas": ready,
            "current_request_rate_rps": current, "predicted_request_rate_rps": forecast,
            "prediction_available": forecast is not None, "sample_timestamp": stamp or str(self.now),
        })
        return self.controller.snapshot()

    def two_replicas(self):
        self.api.replicas.return_value = ReplicaState(2, 2, 2, True, "124")

    def test_predictive_scale_up_capped_at_two(self):
        state = self.tick(forecast=10000)
        self.api.scale.assert_called_once_with(2, "123")
        self.assertEqual(state["reason"], "forecast_scale_up")
        self.assertEqual(state["events"][-1]["result"], "applied")

    def test_scale_down_requires_two_different_samples(self):
        self.two_replicas()
        first = self.tick(forecast=30, ready=2, stamp="first")
        self.assertEqual(first["reason"], "confirming_low_workload")
        self.tick(forecast=30, ready=2, stamp="first")
        self.api.scale.assert_not_called()
        state = self.tick(forecast=31, ready=2, stamp="second")
        self.api.scale.assert_called_once_with(1, "124")
        self.assertEqual(state["desired_replicas"], 1)
        self.assertEqual(state["reason"], "forecast_scale_down")

    def test_bounds_and_hysteresis(self):
        self.assertEqual(self.tick(current=0, forecast=0)["desired_replicas"], 1)
        self.two_replicas()
        self.assertEqual(self.tick(forecast=200, ready=2)["desired_replicas"], 2)
        self.assertEqual(self.tick(forecast=65, ready=2)["reason"], "scale_down_hysteresis")
        self.assertEqual(self.tick(current=75, forecast=40, ready=2)["reason"], "at_target")
        self.api.scale.assert_not_called()

    def test_cooldowns_in_both_directions(self):
        self.now = 59
        self.assertEqual(self.tick()["reason"], "cooldown")
        self.now = 60
        self.tick()
        self.two_replicas()
        self.now = 110
        self.tick(forecast=30, ready=2)
        self.now = 119
        self.assertEqual(self.tick(forecast=30, ready=2)["reason"], "cooldown")
        self.now = 120
        self.tick(forecast=30, ready=2)
        self.api.replicas.return_value = ReplicaState(1, 1, 1, True, "125")
        self.now = 149
        self.assertEqual(self.tick()["reason"], "cooldown")
        self.now = 150
        self.tick()
        self.assertEqual([call.args[0] for call in self.api.scale.call_args_list], [2, 1, 2])

    def test_missing_stale_partial_or_unready_never_scale_down(self):
        self.two_replicas()
        self.tick(forecast=20, ready=2)
        for changes in ({"fresh": False, "ready": 2}, {"current": None, "ready": 2},
                        {"ready": 1}, {"current": float("nan"), "ready": 2}):
            state = self.tick(forecast=20, **changes)
            self.assertEqual(state["reason"], "metrics_missing_stale_or_incomplete")
        self.api.replicas.return_value = ReplicaState(2, 2, 1, False, "124")
        self.assertEqual(self.tick()["reason"], "replicas_not_ready")
        self.api.scale.assert_not_called()

    def test_prediction_error_can_use_fresh_current_rate(self):
        state = self.tick(current=72, forecast=None)
        self.assertEqual(state["reason"], "current_rate_fallback_scale_up")
        self.api.scale.assert_called_once_with(2, "123")

    def test_no_writes_when_unverified_dry_run_or_hpa(self):
        for settings in (Settings(mode="live"), Settings(mode="dry-run", evidence="measured-run")):
            controller = Controller(settings, self.api, clock=lambda: self.now)
            controller.started = 0
            self.controller = controller
            self.assertEqual(self.tick()["events"][-1]["result"], "dry_run")
        self.api.has_hpa.return_value = True
        self.assertEqual(self.tick()["reason"], "hpa_active")
        self.api.scale.assert_not_called()

    def test_mode_telemetry_follows_observed_hpa_and_live_gate(self):
        self.assertEqual(self.tick()["operating_mode"], "PREDICTIVE")
        self.api.has_hpa.return_value = True
        state = self.tick()
        self.assertEqual(state["operating_mode"], "REACTIVE")
        self.assertIn('order_autoscaling_operating_mode{mode="REACTIVE"} 1',
                      prometheus_metrics(state))
        self.api.has_hpa.return_value = False
        self.controller = Controller(Settings(mode="live"), self.api, clock=lambda: self.now)
        self.assertEqual(self.tick()["operating_mode"], "FIXED")
        self.api.has_hpa.side_effect = TimeoutError()
        self.assertEqual(self.tick()["operating_mode"], "UNKNOWN")

    def test_api_failures_hold_and_failed_writes_are_rate_limited(self):
        self.api.has_hpa.side_effect = TimeoutError()
        self.assertEqual(self.tick()["reason"], "kubernetes_read_failed")
        self.api.scale.assert_not_called()
        self.api.has_hpa.side_effect = None
        self.api.scale.side_effect = TimeoutError()
        self.assertEqual(self.tick()["events"][-1]["result"], "api_error")
        self.now += 10
        self.assertEqual(self.tick()["reason"], "cooldown")
        self.api.scale.assert_called_once()
        self.assertIn('order_autoscaling_events_total{result="api_error"} 2',
                      prometheus_metrics(self.controller.snapshot()))

    def test_event_history_bounded(self):
        for _ in range(40):
            self.tick(fresh=False)
            self.tick(forecast=0)
        state = self.controller.snapshot()
        self.assertEqual(len(state["events"]), 30)
        self.assertEqual(state["event_counters"]["held"], 80)

    def test_additional_headroom_applied_once(self):
        measured = Settings(safe_capacity=70)
        self.assertEqual(measured.effective_capacity, 70)
        self.assertEqual(replace(measured, headroom=0.10).effective_capacity, 63)


class KubernetesTests(unittest.TestCase):
    def test_scale_uses_target_subresource_and_resource_version(self):
        api = object.__new__(Kubernetes)
        api.namespace = "demo"
        api.deployment = "/apis/apps/v1/namespaces/demo/deployments/order-service"
        api.request = Mock(return_value={"spec": {"replicas": 2}})
        api.scale(2, "123")
        path, body = api.request.call_args.args
        self.assertTrue(path.endswith("/deployments/order-service/scale"))
        self.assertEqual(body["metadata"]["resourceVersion"], "123")
        with self.assertRaises(ValueError):
            api.scale(3, "123")
        api.request.assert_called_once()

    def test_hpa_matches_target_even_with_different_name(self):
        api = object.__new__(Kubernetes)
        api.hpas = "/hpas"
        api.request = Mock(return_value={"metadata": {}, "items": [{
            "metadata": {"name": "other-name"},
            "spec": {"scaleTargetRef": {"kind": "Deployment", "name": "order-service"}},
        }]})
        self.assertTrue(api.has_hpa())
        api.request.return_value = {"metadata": {"continue": "next"}, "items": []}
        with self.assertRaises(ValueError):
            api.has_hpa()
