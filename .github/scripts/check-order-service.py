"""Verify HTTP and PostgreSQL through an isolated Order Service deployment."""

import json
import sys
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

CLIENT = build_opener(ProxyHandler({}))


def request(base, path, expected=200, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    try:
        response = CLIENT.open(Request(base + path, data, {"Content-Type": "application/json"}), timeout=5)
    except HTTPError as error:
        response = error
    with response:
        if response.status != expected:
            raise AssertionError(f"{path} returned {response.status}, expected {expected}")
        return response.read()


def check(base):
    assert json.loads(request(base, "/actuator/health"))["status"] == "UP"
    assert request(base, "/api/test") == b"Order service is running"
    payload = {"customerName": "CI smoke", "productName": "Notebook", "quantity": 2}
    order = json.loads(request(base, "/api/orders", 201, payload))
    fetched = json.loads(request(base, f"/api/orders/{order['id']}"))
    assert all(fetched[key] == value for key, value in payload.items())
    assert any(item["id"] == order["id"] for item in json.loads(request(base, "/api/orders")))
    request(base, "/api/orders", 400, dict(payload, quantity=0))
    request(base, "/api/orders/9223372036854775807", 404)
    assert b"http_server_requests_seconds_count" in request(base, "/actuator/prometheus")
    print("PostgreSQL-backed REST and Actuator smoke passed")


if __name__ == "__main__":
    check(sys.argv[1].rstrip("/"))
