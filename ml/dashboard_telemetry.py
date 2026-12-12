"""Low-frequency, read-only Kubernetes observations for the demo dashboard."""

from collections import deque
from threading import Lock
from time import monotonic
from urllib.parse import urlencode

from ml.autoscaling import API_ERRORS

POD_LIMIT = 16
POLL_SECONDS = 5
MAX_AGE = 12
UNAVAILABLE_REASONS = {
    "CrashLoopBackOff", "ErrImagePull", "ImagePullBackOff", "CreateContainerConfigError",
    "CreateContainerError", "RunContainerError", "InvalidImageName",
}


def pod_view(pod):
    metadata, status = pod["metadata"], pod.get("status", {})
    conditions = {condition["type"]: condition for condition in status.get("conditions", [])}
    ready = conditions.get("Ready", {}).get("status") == "True"
    phase = status.get("phase")
    failures = [
        container.get("state", {}).get("waiting", {}).get("reason")
        for container in status.get("containerStatuses", []) + status.get("initContainerStatuses", [])
    ]
    failure = next((reason for reason in failures if reason in UNAVAILABLE_REASONS), None)
    scheduled = conditions.get("PodScheduled", {})
    if metadata.get("deletionTimestamp"):
        state, detail = "unavailable", "Terminating"
    elif failure:
        state, detail = "unavailable", failure
    elif phase in {"Failed", "Succeeded", "Unknown"}:
        state, detail = "unavailable", phase
    elif scheduled.get("status") == "False":
        state, detail = "unavailable", scheduled.get("reason") or "Unschedulable"
    elif ready and phase == "Running":
        state, detail = "running", "Ready"
    elif phase == "Running" and any(container.get("started") is True
                                    for container in status.get("containerStatuses", [])):
        state, detail = "unavailable", "Readiness check has not passed"
    elif not phase or phase in {"Pending", "Running"}:
        state, detail = "starting", "Waiting for readiness"
    else:
        state, detail = "unavailable", "Unknown status"
    return {"name": metadata["name"], "state": state, "detail": detail}


class DashboardTelemetry:
    def __init__(self, api):
        self.api = api
        self.pods = None
        self.updated = None
        self.events = deque(maxlen=12)
        self.last_scale = {}
        self.lock = Lock()

    def refresh(self):
        params = urlencode({"labelSelector": "app=order-service", "limit": POD_LIMIT})
        try:
            result = self.api.request(f"/api/v1/namespaces/{self.api.namespace}/pods?{params}")
            if result["metadata"].get("continue"):
                raise ValueError("Pod listing exceeded dashboard limit")
            pods = sorted((pod_view(pod) for pod in result["items"]), key=lambda pod: pod["name"])
        except API_ERRORS:
            pods = None
        with self.lock:
            self.pods = pods
            self.updated = monotonic()
        try:
            hpa = self.api.target_hpa()
        except API_ERRORS:
            return
        if hpa is None:
            self.last_scale.clear()
            return
        uid = hpa["metadata"]["uid"]
        state = hpa.get("status", {})
        timestamp = state.get("lastScaleTime")
        previous = self.last_scale.get(uid)
        desired = state.get("desiredReplicas")
        if timestamp and (previous is None or timestamp != previous[0]):
            with self.lock:
                self.events.append({
                    "timestamp": timestamp,
                    "previous_replicas": previous[1] if previous else None,
                    "desired_replicas": desired,
                    "reason": "hpa_cpu_scaling",
                    "result": "applied",
                    "source": "HPA",
                })
        self.last_scale = {uid: (timestamp, desired)}

    def snapshot(self):
        with self.lock:
            current = self.updated is not None and monotonic() - self.updated <= MAX_AGE
            return {"pods": self.pods if current else None, "hpa_events": list(self.events)}

    def run(self, stop):
        while not stop.is_set():
            started = monotonic()
            self.refresh()
            stop.wait(max(0, POLL_SECONDS - (monotonic() - started)))
