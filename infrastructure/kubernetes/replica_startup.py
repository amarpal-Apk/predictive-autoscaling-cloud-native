"""Measure in-cluster scale-up until a new pod serves HTTP and is a ready endpoint."""

import argparse
import json
import ssl
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ACCOUNT = Path("/var/run/secrets/kubernetes.io/serviceaccount")
API = "https://kubernetes.default.svc"
NAMESPACE = "mtech-order"
SCALE = f"/apis/apps/v1/namespaces/{NAMESPACE}/deployments/order-service/scale"
PODS = f"/api/v1/namespaces/{NAMESPACE}/pods"
SLICES = f"/apis/discovery.k8s.io/v1/namespaces/{NAMESPACE}/endpointslices"
POLL_SECONDS = 0.2
TIMEOUT_SECONDS = 150


def request_api(path, *, replicas=None):
    headers = {"Authorization": f"Bearer {(ACCOUNT / 'token').read_text().strip()}"}
    body = None
    if replicas is not None:
        headers["Content-Type"] = "application/merge-patch+json"
        body = json.dumps({"spec": {"replicas": replicas}}).encode()
    request = Request(API + path, data=body, headers=headers, method="PATCH" if body else "GET")
    with urlopen(request, context=ssl.create_default_context(cafile=ACCOUNT / "ca.crt"),
                 timeout=5) as response:
        return json.load(response)


def order_pods():
    selector = urlencode({"labelSelector": "app=order-service"})
    return request_api(f"{PODS}?{selector}")["items"]


def ready_endpoint_uids():
    selector = urlencode({"labelSelector": "kubernetes.io/service-name=order-service"})
    slices = request_api(f"{SLICES}?{selector}")["items"]
    return {
        endpoint["targetRef"]["uid"]
        for slice_ in slices
        for endpoint in slice_.get("endpoints", [])
        if endpoint.get("conditions", {}).get("ready") and endpoint.get("targetRef", {}).get("uid")
    }


def serves_requests(pod_ip):
    try:
        with urlopen(f"http://{pod_ip}:8080/api/test", timeout=0.3) as response:
            return response.status == 200
    except (URLError, OSError):
        return False


def wait_for_one_pod():
    deadline = time.monotonic() + TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        pods = order_pods()
        if len(pods) == 1:
            pod = pods[0]["metadata"]
            if not pod.get("deletionTimestamp") and pod["uid"] in ready_endpoint_uids():
                return pod["uid"]
        time.sleep(POLL_SECONDS)
    raise TimeoutError("Timed out waiting for one ready order-service pod")


def measure_scale_up(original_uid):
    started_utc = datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    request_api(SCALE, replicas=2)
    accepted = time.monotonic() - start
    new_pod = direct_http = endpoint_ready = None
    while time.monotonic() - start < TIMEOUT_SECONDS:
        for pod in order_pods():
            metadata = pod["metadata"]
            if metadata["uid"] == original_uid or metadata.get("deletionTimestamp"):
                continue
            if new_pod is None or metadata["uid"] != new_pod["uid"]:
                new_pod = metadata
                direct_http = endpoint_ready = None
            pod_ip = pod.get("status", {}).get("podIP")
            if direct_http is None and pod_ip and serves_requests(pod_ip):
                direct_http = time.monotonic() - start
            if endpoint_ready is None and metadata["uid"] in ready_endpoint_uids():
                endpoint_ready = time.monotonic() - start
            if direct_http is not None and endpoint_ready is not None:
                return {
                    "started_utc": started_utc,
                    "original_pod_uid": original_uid,
                    "new_pod": new_pod["name"],
                    "new_pod_uid": new_pod["uid"],
                    "scale_acknowledged_seconds": accepted,
                    "first_direct_http_200_seconds": direct_http,
                    "first_ready_service_endpoint_seconds": endpoint_ready,
                    "time_to_serve_seconds": max(direct_http, endpoint_ready),
                }
        time.sleep(POLL_SECONDS)
    raise TimeoutError("New replica did not serve traffic within the measurement window")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=5, choices=range(1, 11))
    args = parser.parse_args()
    if request_api(SCALE)["spec"]["replicas"] != 1:
        parser.error("Start with the testbed scaled to one replica")
    for trial in range(1, args.trials + 1):
        baseline = wait_for_one_pod()
        try:
            print(json.dumps({"trial": trial, **measure_scale_up(baseline)}), flush=True)
        finally:
            request_api(SCALE, replicas=1)
            wait_for_one_pod()


if __name__ == "__main__":
    main()
