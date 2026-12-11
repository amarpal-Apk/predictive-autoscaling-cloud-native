import io
import json
import tempfile
import threading
import time
import unittest
from datetime import datetime
from http.server import HTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener

from ml.forecast_runtime import HORIZON_SECONDS, predict
from ml.prediction_service import Prometheus, Predictor, handler, load_model, poll_once, prometheus_text, queries

MODEL_PATH = Path("experiments/results/hello-linear-20261211T111143Z/model.json")


class PredictorTests(unittest.TestCase):
    def setUp(self):
        self.model = load_model(MODEL_PATH)
        self.predictor = Predictor(self.model)

    def ingest(self, stamp, rate):
        self.predictor.ingest(stamp, {"current_request_rate_rps": rate, "oldest_scrape": stamp})

    def test_forecast_waits_for_six_consecutive_samples_and_reuses_model(self):
        rates = [1, 2, 3, 4, 5, 6]
        for index, rate in enumerate(rates):
            stamp = 100 + index * 5
            self.ingest(stamp, rate)
            self.assertEqual(self.predictor.status(stamp)["prediction_available"], index == 5)
        result = self.predictor.status(126)
        self.assertEqual(result["predicted_request_rate_rps"], predict(self.model, rates))
        predicted = datetime.fromisoformat(result["prediction_timestamp"])
        target = datetime.fromisoformat(result["target_forecast_timestamp"])
        self.assertEqual((target - predicted).seconds, HORIZON_SECONDS)
        self.assertIsNone(result["cpu_cores_used"])
        self.assertIn("workload_prediction_prediction_available 1", prometheus_text(result))
        self.assertNotIn("workload_prediction_cpu_cores_used", prometheus_text(result))

    def test_missing_stale_and_skipped_samples_cannot_be_used(self):
        for stamp in range(100, 126, 5):
            self.ingest(stamp, 5)
        self.assertIsNone(self.predictor.status(138)["current_request_rate_rps"])
        self.assertIsNone(self.predictor.status(138)["predicted_request_rate_rps"])
        self.predictor.ingest(140, {"oldest_scrape": 135})
        self.assertEqual(self.predictor.status(140)["history_samples"], 0)
        self.ingest(145, 0)
        self.assertEqual(self.predictor.status(145)["current_request_rate_rps"], 0)
        self.predictor.ingest(150, {"oldest_scrape": 120, "current_request_rate_rps": 1})
        self.assertEqual(self.predictor.status(150)["status"], "missing_or_stale_metrics")
        self.ingest(155, 5)
        self.ingest(165, 6)
        self.assertEqual(self.predictor.status(165)["history_samples"], 1)

    def test_retry_is_bounded_and_connection_failure_clears_history(self):
        class Unreachable:
            calls = 0

            def sample(self, timestamp):
                self.calls += 1
                raise URLError("unreachable")

        client = Unreachable()
        self.ingest(100, 15)
        poll_once(client, self.predictor, 105)
        self.assertEqual(client.calls, 2)
        status = self.predictor.status(105)
        self.assertEqual(status["status"], "prometheus_unavailable")
        self.assertEqual(status["history_samples"], 0)
        self.assertFalse(status["metrics_fresh"])

    def test_invalid_bundle_and_prediction_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "model.json"
            invalid = dict(self.model, preprocessing=dict(mean=[0] * 5, scale=[0] * 5))
            path.write_text(json.dumps(invalid))
            with self.assertRaises(ValueError):
                load_model(path)
        broken = Predictor(invalid)
        for stamp in range(100, 126, 5):
            broken.ingest(stamp, {"current_request_rate_rps": 1, "oldest_scrape": stamp})
        self.assertEqual(broken.status(125)["status"], "prediction_error")
        self.assertFalse(broken.status(125)["prediction_available"])
        self.assertEqual(Predictor(None).status(125)["status"], "invalid_model")


class PrometheusTests(unittest.TestCase):
    def test_route_and_per_series_rates(self):
        result = queries("order-service", "/api/orders/{id}")
        self.assertIn('uri="/api/orders/{id}"', result["current_request_rate_rps"])
        self.assertIn("sum by(instance)(rate(http_server_requests_seconds_count", result["current_request_rate_rps"])
        self.assertIn("[15s]", result["p95_latency_ms"])
        self.assertIn("== count(up", result["current_request_rate_rps"])
        for path in ("/actuator", "/actuator/health", "/metrics", "/api/hello?x=1"):
            with self.assertRaises(ValueError):
                queries("order-service", path)

    def test_nonfinite_values_are_not_zero(self):
        payload = {"status": "success", "data": {"resultType": "vector", "result": [
            {"metric": {"forecast_field": "p95_latency_ms"}, "value": [100, "NaN"]},
            {"metric": {"forecast_field": "current_request_rate_rps"}, "value": [100, "0"]},
        ]}}

        class Fixture:
            def open(self, url, timeout):
                return io.BytesIO(json.dumps(payload).encode())

        client = Prometheus("http://localhost:9090", "order-service", "/api/hello")
        client.client = Fixture()
        self.assertEqual(client.sample(100), {"current_request_rate_rps": 0})


class HttpTests(unittest.TestCase):
    def test_http_status_during_warmup_and_ready(self):
        predictor = Predictor(load_model(MODEL_PATH))
        client = build_opener(ProxyHandler({}))
        with HTTPServer(("127.0.0.1", 0), handler(predictor)) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()

            def url(path):
                return f"http://127.0.0.1:{server.server_port}/{path}"

            try:
                with self.assertRaises(HTTPError) as error:
                    client.open(url("predict"), timeout=2)
                self.assertEqual(error.exception.code, 503)
                with client.open(url("status"), timeout=2) as response:
                    self.assertFalse(json.load(response)["prediction_available"])
                last = int(time.time())
                for stamp in range(last - 25, last + 1, 5):
                    predictor.ingest(stamp, {"current_request_rate_rps": 5, "oldest_scrape": stamp})
                for path in ("health", "predict"):
                    with client.open(url(path), timeout=2) as response:
                        self.assertTrue(json.load(response)["prediction_available"])
                with client.open(url("metrics"), timeout=2) as response:
                    self.assertIn(b"workload_prediction_prediction_available 1", response.read())
            finally:
                server.shutdown()
                worker.join(timeout=2)
