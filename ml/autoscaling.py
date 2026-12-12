"""Bounded Order Service autoscaling through the Kubernetes scale subresource."""

import json
import math
import ssl
import threading
import time
from collections import Counter, deque
from dataclasses import dataclass
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener

TARGET = "order-service"
MIN_REPLICAS = 1
MAX_REPLICAS = 2
MAX_API_RESPONSE = 1024 * 1024
SERVICE_ACCOUNT = Path("/var/run/secrets/kubernetes.io/serviceaccount")
API_ERRORS = (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError)


@dataclass(frozen=True)
class Settings:
    mode: str = "dry-run"
    safe_capacity: float = 70
    evidence: str = ""
    headroom: float = 0
    down_ratio: float = 0.85
    interval: int = 10
    up_cooldown: int = 30
    down_cooldown: int = 60

    def __post_init__(self):
        if self.mode not in {"off", "dry-run", "live"}:
            raise ValueError("SCALING_MODE must be off, dry-run or live")
        if not math.isfinite(self.safe_capacity) or self.safe_capacity <= 0:
            raise ValueError("SAFE_CAPACITY_RPS must be positive and finite")
        if not 0 <= self.headroom < 1 or not 0 < self.down_ratio < 1:
            raise ValueError("Invalid scaling headroom or down hysteresis")
        if self.safe_capacity * (1 - self.headroom) <= 0:
            raise ValueError("Effective capacity must be positive")
        if min(self.interval, self.up_cooldown, self.down_cooldown) <= 0:
            raise ValueError("Scaling intervals must be positive")

    @classmethod
    def from_env(cls, env):
        return cls(
            mode=env.get("SCALING_MODE", "off"),
            safe_capacity=float(env.get("SAFE_CAPACITY_RPS", "70")),
            evidence=env.get("CAPACITY_EVIDENCE", "").strip(),
            headroom=float(env.get("SCALING_EXTRA_HEADROOM", "0")),
            down_ratio=float(env.get("SCALING_DOWN_RATIO", "0.85")),
            interval=int(env.get("SCALING_INTERVAL_SECONDS", "10")),
            up_cooldown=int(env.get("SCALING_UP_COOLDOWN_SECONDS", "30")),
            down_cooldown=int(env.get("SCALING_DOWN_COOLDOWN_SECONDS", "60")),
        )

    @property
    def effective_mode(self):
        return "dry-run" if self.mode == "live" and not self.evidence else self.mode

    @property
    def effective_capacity(self):
        return self.safe_capacity * (1 - self.headroom)


@dataclass(frozen=True)
class ReplicaState:
    desired: int
    current: int
    ready: int
    settled: bool
    version: str


class Kubernetes:
    def __init__(self, directory=SERVICE_ACCOUNT):
        self.directory = directory
        self.namespace = (directory / "namespace").read_text().strip()
        self.deployment = f"/apis/apps/v1/namespaces/{self.namespace}/deployments/{TARGET}"
        self.hpas = f"/apis/autoscaling/v2/namespaces/{self.namespace}/horizontalpodautoscalers?limit=100"
        context = ssl.create_default_context(cafile=str(directory / "ca.crt"))
        self.client = build_opener(ProxyHandler({}), HTTPSHandler(context=context))

    def request(self, path, body=None):
        token = (self.directory / "token").read_text().strip()
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode() if body is not None else None
        request = Request("https://kubernetes.default.svc" + path, data, headers,
                          method="PUT" if data is not None else "GET")
        with self.client.open(request, timeout=2) as response:
            result = response.read(MAX_API_RESPONSE + 1)
        if len(result) > MAX_API_RESPONSE:
            raise ValueError("Kubernetes response exceeded maximum size")
        return json.loads(result)

    def replicas(self):
        deployment = self.request(self.deployment)
        scale = self.request(self.deployment + "/scale")
        metadata, status = deployment["metadata"], deployment.get("status", {})
        desired = scale["spec"]["replicas"]
        current = status.get("replicas", 0)
        ready = status.get("readyReplicas", 0)
        version = scale["metadata"]["resourceVersion"]
        settled = (metadata["resourceVersion"] == version
                   and status.get("observedGeneration") == metadata["generation"]
                   and current == ready == status.get("updatedReplicas") == desired)
        return ReplicaState(desired, current, ready, settled, version)

    def target_hpa(self):
        result = self.request(self.hpas)
        if result["metadata"].get("continue"):
            raise ValueError("Cannot verify HPA ownership within one page")
        for item in result["items"]:
            ref = item["spec"]["scaleTargetRef"]
            if ref["kind"] == "Deployment" and ref["name"] == TARGET:
                return item
        return None

    def has_hpa(self):
        return self.target_hpa() is not None

    def scale(self, replicas, version):
        if replicas not in (MIN_REPLICAS, MAX_REPLICAS):
            raise ValueError("Replica count outside supported range")
        result = self.request(self.deployment + "/scale", {
            "apiVersion": "autoscaling/v1",
            "kind": "Scale",
            "metadata": {
                "name": TARGET, "namespace": self.namespace, "resourceVersion": version,
            },
            "spec": {"replicas": replicas},
        })
        if result["spec"]["replicas"] != replicas:
            raise ValueError("Kubernetes did not confirm requested replica count")


def error_identifier(error):
    return error.code if isinstance(error, HTTPError) else type(error).__name__


def valid_rate(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


class Controller:
    def __init__(self, settings, api, clock=time.monotonic):
        self.settings, self.api, self.clock = settings, api, clock
        self.started = clock()
        self.last_action = None
        self.low_count = 0
        self.low_sample = None
        self.lock = threading.Lock()
        self.events = deque(maxlen=30)
        self.counters = Counter()
        self.last_event_key = None
        self.state = {
            "mode": settings.effective_mode, "configured_mode": settings.mode,
            "operating_mode": "FIXED" if settings.mode == "off" else "UNKNOWN",
            "capacity_verified": bool(settings.evidence), "capacity_evidence": settings.evidence,
            "safe_capacity_rps": settings.safe_capacity,
            "effective_capacity_rps": settings.effective_capacity,
            "current_replicas": None, "ready_replicas": None,
            "configured_replicas": None, "desired_replicas": None,
            "current_request_rate_rps": None, "predicted_request_rate_rps": None,
            "reason": "disabled" if settings.mode == "off" else "starting",
        }

    def snapshot(self):
        with self.lock:
            return {**self.state, "events": list(self.events), "event_counters": dict(self.counters)}

    def record(self, observation, desired, reason, result="held", error=None):
        previous = observation["configured_replicas"]
        key = (previous, desired, reason, result)
        with self.lock:
            self.state.update(observation, desired_replicas=desired, reason=reason,
                              observed_at=datetime.now(timezone.utc).isoformat())
            if key != self.last_event_key or result in {"applied", "api_error"}:
                self.events.append({
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "previous_replicas": previous, "desired_replicas": desired,
                    "reason": reason, "result": result, "error": error,
                    "current_request_rate_rps": observation["current_request_rate_rps"],
                    "predicted_request_rate_rps": observation["predicted_request_rate_rps"],
                })
                self.counters[result] += 1
            self.last_event_key = key

    def reset_low(self):
        self.low_count = 0
        self.low_sample = None

    def evaluate(self, sample):
        # Read telemetry again after Kubernetes reads so a slow API cannot turn
        # an expired sample into a scale-down decision.
        observation = dict.fromkeys((
            "current_replicas", "ready_replicas", "configured_replicas",
            "current_request_rate_rps", "predicted_request_rate_rps",
        ))
        observation["operating_mode"] = "UNKNOWN"
        try:
            replicas = self.api.replicas()
            observation.update(current_replicas=replicas.current, ready_replicas=replicas.ready,
                               configured_replicas=replicas.desired)
            hpa = self.api.has_hpa()
        except API_ERRORS as error:
            self.reset_low()
            self.record(observation, observation["configured_replicas"], "kubernetes_read_failed",
                        "api_error", error_identifier(error))
            return

        if hpa:
            observation["operating_mode"] = "REACTIVE"
        elif self.settings.effective_mode == "live":
            observation["operating_mode"] = "PREDICTIVE"
        elif replicas.desired == MIN_REPLICAS:
            observation["operating_mode"] = "FIXED"
        metrics = sample()
        current = metrics.get("current_request_rate_rps")
        forecast = metrics.get("predicted_request_rate_rps")
        fresh = (metrics.get("metrics_fresh") and valid_rate(current)
                 and metrics.get("scraped_replicas") == replicas.ready)
        predicted = fresh and metrics.get("prediction_available") and valid_rate(forecast)
        observation.update(current_request_rate_rps=current if fresh else None,
                           predicted_request_rate_rps=forecast if predicted else None)
        if hpa:
            reason = "hpa_active"
        elif not replicas.settled:
            reason = "replicas_not_ready"
        elif not MIN_REPLICAS <= replicas.desired <= MAX_REPLICAS:
            reason = "replicas_outside_supported_range"
        elif not fresh:
            reason = "metrics_missing_stale_or_incomplete"
        else:
            self.decide(replicas, observation, metrics.get("sample_timestamp"))
            return
        self.reset_low()
        self.record(observation, replicas.desired, reason)

    def decide(self, replicas, observation, sample_timestamp):
        current = observation["current_request_rate_rps"]
        forecast = observation["predicted_request_rate_rps"]
        workload = max(current, forecast) if forecast is not None else current
        capacity = self.settings.effective_capacity
        desired = MAX_REPLICAS if workload > capacity else MIN_REPLICAS
        source = ("current_rate_fallback" if forecast is None else
                  "forecast" if forecast >= current else "current_rate_guard")

        if desired == replicas.desired:
            self.reset_low()
            self.record(observation, desired, "at_target")
            return
        if desired < replicas.desired:
            if workload > capacity * self.settings.down_ratio:
                self.reset_low()
                self.record(observation, replicas.desired, "scale_down_hysteresis")
                return
            if sample_timestamp and sample_timestamp != self.low_sample:
                self.low_sample = sample_timestamp
                self.low_count += 1
            if self.low_count < 2:
                self.record(observation, desired, "confirming_low_workload")
                return
        else:
            self.reset_low()

        now = self.clock()
        cooldown = (self.settings.up_cooldown if desired > replicas.desired
                    else self.settings.down_cooldown)
        if (now - self.started < max(self.settings.up_cooldown, self.settings.down_cooldown)
                or (self.last_action is not None and now - self.last_action < cooldown)):
            self.record(observation, desired, "cooldown")
            return

        reason = f"{source}_{'scale_up' if desired > replicas.desired else 'scale_down'}"
        if self.settings.effective_mode != "live":
            self.record(observation, desired, reason, "dry_run")
            return
        # A timed-out write may have committed. Wait before another attempt and
        # use the next evaluation's reads to reconcile what Kubernetes applied.
        self.last_action = now
        self.reset_low()
        try:
            self.api.scale(desired, replicas.version)
        except API_ERRORS as error:
            self.record(observation, desired, reason, "api_error", error_identifier(error))
        else:
            self.record(observation, desired, reason, "applied")


def run(controller, sample, stop):
    interval = controller.settings.interval
    deadline = time.monotonic()
    while not stop.is_set():
        controller.evaluate(sample)
        deadline += interval
        delay = deadline - time.monotonic()
        if delay <= 0:
            deadline = time.monotonic() + interval
            delay = interval
        stop.wait(delay)


def prometheus_metrics(state):
    lines = []
    for field in ("current_replicas", "ready_replicas", "configured_replicas", "desired_replicas",
                  "current_request_rate_rps", "predicted_request_rate_rps"):
        name = f"order_autoscaling_{field}"
        lines.append(f"# TYPE {name} gauge")
        if state[field] is not None:
            lines.append(f"{name} {state[field]}")
    labels = f'mode={json.dumps(state["mode"])},reason={json.dumps(state["reason"])}'
    operating_mode = json.dumps(state["operating_mode"])
    lines.extend(("# TYPE order_autoscaling_operating_mode gauge",
                  f"order_autoscaling_operating_mode{{mode={operating_mode}}} 1",
                  "# TYPE order_autoscaling_state gauge", f"order_autoscaling_state{{{labels}}} 1",
                  "# TYPE order_autoscaling_events_total counter"))
    for result, count in sorted(state["event_counters"].items()):
        lines.append(f'order_autoscaling_events_total{{result="{result}"}} {count}')
    return "\n".join(lines) + "\n"
