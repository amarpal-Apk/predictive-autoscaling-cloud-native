"""Serve an offline-trained hello workload model using live Prometheus samples."""

import json
import logging
import math
import os
import threading
import time
from collections import deque
from datetime import datetime, timezone
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, build_opener

from ml import autoscaling
from ml.dashboard_telemetry import DashboardTelemetry
from ml.forecast_runtime import FEATURES, HORIZON_SECONDS, SAMPLE_SECONDS, WINDOW, predict

MAX_AGE = 12
SCRAPE_MAX_AGE = 2 * SAMPLE_SECONDS
HTTP_TIMEOUT = 1.5
MAX_RESPONSE = 64 * 1024
FIELDS = (
    "current_request_rate_rps", "p95_latency_ms", "jvm_memory_mb",
    "process_cpu_usage", "cpu_cores_used",
)


def queries(job, endpoint):
    if (not endpoint.startswith("/") or "?" in endpoint or "#" in endpoint
            or endpoint.rstrip("/") in ("/actuator", "/metrics", "/prometheus")
            or endpoint.startswith("/actuator/")):
        raise ValueError("WORKLOAD_ENDPOINT must be an application route")
    selector = f"job={json.dumps(job, ensure_ascii=False)}"
    tagged = f"{selector},uri={json.dumps(endpoint, ensure_ascii=False)}"
    up = f"up{{{selector}}}"
    counter = f"http_server_requests_seconds_count{{{tagged}}}"
    # A new target may lack its route counter. Refuse partial totals until each
    # discovered target is up and has a recent counter and a usable rate.
    recent = f"max by(instance)(timestamp({counter})) >= time() - {SCRAPE_MAX_AGE}"
    rates = f"(sum by(instance)(rate({counter}[15s])) and on(instance) ({recent}) and on(instance) ({up} == 1))"
    ready = f"(min({up}) == 1) and (max(time() - timestamp({up})) <= {SCRAPE_MAX_AGE})"
    enough = f"(count({rates}) == count({up}))"
    return {
        "current_request_rate_rps": f"sum({rates}) and {ready} and {enough}",
        "p95_latency_ms": (
            "1000 * histogram_quantile(0.95,sum by (le)"
            f"(rate(http_server_requests_seconds_bucket{{{tagged}}}[15s])))"
        ),
        "jvm_memory_mb": f"sum(jvm_memory_used_bytes{{{selector}}}) / 1024 / 1024",
        "process_cpu_usage": f"sum(process_cpu_usage{{{selector}}})",
        "cpu_cores_used": f"sum(rate(process_cpu_time_ns_total{{{selector}}}[15s])) / 1e9",
        "scraped_replicas": f"count(({up} == 1) and (time() - timestamp({up}) <= {SCRAPE_MAX_AGE}))",
        "oldest_scrape": f"min(timestamp({up}))",
    }


class Prometheus:
    def __init__(self, base_url, job, endpoint):
        url = urlsplit(base_url)
        if url.scheme not in ("http", "https") or not url.hostname or url.query or url.fragment:
            raise ValueError("PROMETHEUS_URL must be an HTTP(S) base URL")
        self.url = base_url.rstrip("/") + "/api/v1/query"
        self.expression = " or ".join(
            f'label_replace(({query}),"forecast_field","{field}","__name__",".*")'
            for field, query in queries(job, endpoint).items()
        )
        # Prometheus is normally reached over the Compose network. Docker may
        # inject a host HTTP proxy that cannot resolve internal service names.
        self.client = build_opener(ProxyHandler({}))

    def sample(self, timestamp):
        params = urlencode({"query": self.expression, "time": timestamp, "timeout": "1s"})
        with self.client.open(f"{self.url}?{params}", timeout=HTTP_TIMEOUT) as response:
            body = response.read(MAX_RESPONSE + 1)
        if len(body) > MAX_RESPONSE:
            raise ValueError("Prometheus result is too large")
        payload = json.loads(body)
        if payload["status"] != "success" or payload["data"]["resultType"] != "vector":
            raise ValueError("Unexpected Prometheus result")
        result, seen = {}, set()
        for item in payload["data"]["result"]:
            field = item["metric"]["forecast_field"]
            if field not in (*FIELDS, "oldest_scrape", "scraped_replicas") or field in seen:
                raise ValueError("Unexpected or duplicate metric")
            seen.add(field)
            value = float(item["value"][1])
            if math.isfinite(value) and value >= 0:
                result[field] = value
        return result


def load_model(path):
    with open(path, "rb") as source:
        data = source.read(32 * 1024 + 1)
    if len(data) > 32 * 1024:
        raise ValueError("Model bundle exceeds the size limit")
    model = json.loads(data)
    if (model["model_type"] != "linear_regression"
            or model["target"] != "offered_rps" or model["input"] != "prometheus_actual_rps"
            or not isinstance(model["model_version"], str) or not model["model_version"].strip()):
        raise ValueError("Invalid workload model contract")
    scaler = model["preprocessing"]
    for values in (model["coefficients"], scaler["mean"], scaler["scale"]):
        if (not isinstance(values, list) or len(values) != len(FEATURES)
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in values)):
            raise ValueError("Invalid model parameter vector")
    if (any(value <= 0 for value in scaler["scale"]) or type(model["intercept"]) not in (int, float)
            or not math.isfinite(model["intercept"])):
        raise ValueError("Invalid model scaling or intercept")
    predict(model, [0] * WINDOW)
    return model


def utc(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat() if timestamp is not None else None


class Predictor:
    def __init__(self, model, endpoint="/api/hello"):
        self.model = model
        self.endpoint = endpoint
        self.history = deque(maxlen=WINDOW)
        self.lock = threading.Lock()
        self.timestamp = None
        self.latest_scrape = None
        self.values = {}
        self.forecast = None
        self.reason = "waiting_for_metrics"

    def ingest(self, timestamp, values, *, failed=False):
        with self.lock:
            if self.timestamp is not None and timestamp <= self.timestamp:
                return
            consecutive = self.timestamp is not None and timestamp - self.timestamp == SAMPLE_SECONDS
            self.timestamp = timestamp
            self.values = values
            self.latest_scrape = values.get("oldest_scrape")
            self.forecast = None
            current = values.get("current_request_rate_rps")
            if (current is None or self.latest_scrape is None
                    or not 0 <= timestamp - self.latest_scrape <= SCRAPE_MAX_AGE):
                self.history.clear()
                self.reason = "prometheus_unavailable" if failed else "missing_or_stale_metrics"
                return
            if not consecutive:
                self.history.clear()
            self.history.append(current)
            self.reason = "warming_up"
            if self.model is not None and len(self.history) == WINDOW:
                try:
                    self.forecast = predict(self.model, self.history)
                    self.reason = "ready"
                except (ArithmeticError, ValueError, TypeError, KeyError):
                    self.reason = "prediction_error"

    def status(self, now=None):
        now = time.time() if now is None else now
        with self.lock:
            age = now - self.latest_scrape if self.latest_scrape is not None else None
            fresh = (age is not None and 0 <= age <= MAX_AGE and self.timestamp is not None
                     and 0 <= now - self.timestamp <= MAX_AGE
                     and self.reason not in ("missing_or_stale_metrics", "prometheus_unavailable"))
            estimate = self.forecast if fresh else None
            reason = self.reason
            if self.model is None:
                reason = "invalid_model"
            elif not fresh and reason in ("ready", "warming_up", "prediction_error"):
                reason = "stale_metrics"
            status = {key: self.values.get(key) if fresh else None for key in FIELDS}
            status.update(
                healthy=self.model is not None and fresh and reason != "prediction_error",
                status=reason, endpoint=self.endpoint, history_samples=len(self.history),
                metrics_fresh=fresh, metrics_age_seconds=age,
                scraped_replicas=self.values.get("scraped_replicas") if fresh else None,
                sample_timestamp=utc(self.timestamp),
                predicted_request_rate_rps=estimate, prediction_available=estimate is not None,
                prediction_timestamp=utc(self.timestamp) if estimate is not None else None,
                target_forecast_timestamp=utc(self.timestamp + HORIZON_SECONDS) if estimate is not None else None,
                prediction_horizon_seconds=HORIZON_SECONDS,
                model_version=self.model["model_version"] if self.model is not None else None,
            )
            return status


def poll_once(client, predictor, timestamp):
    for _ in range(2):
        try:
            values = client.sample(timestamp)
        except (OSError, HTTPException, ArithmeticError, ValueError, KeyError, TypeError) as error:
            logging.debug("Prometheus poll failed (%s)", type(error).__name__)
        else:
            predictor.ingest(timestamp, values)
            return
    predictor.ingest(timestamp, {}, failed=True)


def poll(client, predictor, stop):
    last = None
    while not stop.is_set():
        timestamp = int(time.time()) // SAMPLE_SECONDS * SAMPLE_SECONDS
        if last is None or timestamp > last:
            poll_once(client, predictor, timestamp)
            last = timestamp
        stop.wait(max(0.05, timestamp + SAMPLE_SECONDS - time.time()))


def prometheus_text(status):
    keys = (*FIELDS, "predicted_request_rate_rps", "prediction_available", "metrics_fresh",
            "metrics_age_seconds", "prediction_horizon_seconds", "history_samples")
    lines = []
    for key in keys:
        value = status[key]
        if value is not None:
            name = f"workload_prediction_{key}"
            lines.extend((f"# TYPE {name} gauge", f"{name} {int(value) if isinstance(value, bool) else value}"))
    for key in ("prediction_timestamp", "target_forecast_timestamp"):
        if status[key] is not None:
            name = f"workload_prediction_{key}_seconds"
            lines.extend((f"# TYPE {name} gauge", f"{name} {datetime.fromisoformat(status[key]).timestamp()}"))
    if status["model_version"] is not None:
        version = json.dumps(status["model_version"], ensure_ascii=False)
        lines.extend(("# TYPE workload_prediction_model_info gauge",
                      f"workload_prediction_model_info{{version={version}}} 1"))
    return "\n".join(lines) + "\n"


def handler(predictor, controller=None, dashboard=None):
    directory = Path(__file__).parent
    assets = {
        "/dashboard": (directory / "autoscaling_dashboard.html", "text/html; charset=utf-8"),
        "/dashboard.css": (directory / "autoscaling_dashboard.css", "text/css; charset=utf-8"),
        "/dashboard.js": (directory / "autoscaling_dashboard.js", "text/javascript; charset=utf-8"),
    }
    assets = {route: (file.read_bytes(), media) for route, (file, media) in assets.items()}

    class Handler(BaseHTTPRequestHandler):
        timeout = 2

        def log_message(self, *args):
            pass

        def do_GET(self):
            path = urlsplit(self.path).path
            if path in assets:
                body, media = assets[path]
                self.respond(body, 200, media)
                return
            if path not in ("/health", "/predict", "/status", "/metrics", "/scaling"):
                self.send_error(404)
                return
            status = predictor.status()
            if path == "/metrics":
                metrics = prometheus_text(status)
                if controller is not None:
                    metrics += autoscaling.prometheus_metrics(controller.snapshot())
                body = metrics.encode()
                code, content_type = 200, "text/plain; version=0.0.4; charset=utf-8"
            else:
                scaling = controller.snapshot() if controller is not None else {"mode": "off"}
                if path == "/scaling":
                    status = scaling
                elif path == "/status":
                    status["scaling"] = scaling
                    if dashboard is not None:
                        status["dashboard"] = dashboard.snapshot()
                body = json.dumps(status, allow_nan=False).encode()
                content_type = "application/json"
                unavailable = (path == "/health" and not status["healthy"]) or (
                    path == "/predict" and not status["prediction_available"]
                )
                code = 503 if unavailable else 200
            self.respond(body, code, content_type)

        def respond(self, body, code, content_type):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

    return Handler


def main():
    logging.basicConfig(level=logging.INFO)
    endpoint = os.getenv("WORKLOAD_ENDPOINT", "/api/hello")
    client = Prometheus(os.getenv("PROMETHEUS_URL", "http://127.0.0.1:9090"),
                        os.getenv("PROMETHEUS_JOB", "order-service"), endpoint)
    try:
        model = load_model(Path(os.getenv("MODEL_PATH", "experiments/results/hello-linear-20261211T111143Z/model.json")))
    except (OSError, ArithmeticError, ValueError, TypeError, KeyError) as error:
        logging.error("Could not load workload model (%s)", type(error).__name__)
        model = None
    predictor = Predictor(model, endpoint)
    stop = threading.Event()
    settings = autoscaling.Settings.from_env(os.environ)
    if settings.mode != "off" and endpoint != "/api/hello":
        raise ValueError("Order Service capacity is calibrated only for /api/hello")
    api = autoscaling.Kubernetes() if settings.mode != "off" else None
    controller = autoscaling.Controller(settings, api)
    dashboard = DashboardTelemetry(api) if api is not None else None
    scaling_worker = threading.Thread(target=autoscaling.run,
                                      args=(controller, predictor.status, stop), daemon=True)
    worker = threading.Thread(target=poll, args=(client, predictor, stop), daemon=True)
    with HTTPServer(("0.0.0.0", int(os.getenv("PORT", "8090"))), handler(predictor, controller, dashboard)) as server:
        worker.start()
        if settings.mode != "off":
            scaling_worker.start()
            threading.Thread(target=dashboard.run, args=(stop,), daemon=True).start()
        logging.info("Prediction service listening on port %s", server.server_port)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            worker.join(timeout=HTTP_TIMEOUT * 2 + 1)


if __name__ == "__main__":
    main()
