"""Verify Grafana provisioning, live queries and refresh against the Kind stack."""

import json
import math
import shutil
import sys
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import ProxyHandler, build_opener

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:18093"
UID = "predictive-autoscaling"
PROXY = "/api/datasources/proxy/uid/prometheus/api/v1/query?"
HTTP = build_opener(ProxyHandler({}))
OUT = Path(sys.argv[1])


def get(path):
    with HTTP.open(BASE + path, timeout=8) as response:
        return json.load(response)


def query(expression):
    result = get(PROXY + urlencode({"query": expression}))
    assert result["status"] == "success", result
    return [
        {"labels": item["metric"], "value": float(item["value"][1])}
        for item in result["data"]["result"] if math.isfinite(float(item["value"][1]))
    ]


def wait_query(page, expression, accept, timeout=130):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = query(expression)
        if accept(result):
            return result
        page.wait_for_timeout(1500)
    raise AssertionError(f"Expected live values for {expression}: {result}")


def main():
    assert get("/api/health")["database"] == "ok"
    assert get("/api/datasources/uid/prometheus/health")["status"] == "OK"
    assert [item["uid"] for item in get("/api/search?type=dash-db")] == [UID]
    response = get(f"/api/dashboards/uid/{UID}")
    assert response["meta"]["provisioned"], response["meta"]
    dashboard = response["dashboard"]
    assert dashboard["refresh"] == "10s" and len(dashboard["panels"]) == 13
    panels = {panel["title"]: panel["targets"] for panel in dashboard["panels"]}
    expressions = {title: targets[0]["expr"] for title, targets in panels.items()}

    with sync_playwright() as playwright:
        chrome = shutil.which("google-chrome")
        browser = playwright.chromium.launch(
            executable_path=chrome, channel=None if chrome else "chromium",
            args=["--no-proxy-server"],
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1050})
        errors, query_times, asset_errors, console = [], [], [], []

        def record(response):
            if "/public/build/" in response.url and response.status >= 400:
                asset_errors.append(f"HTTP {response.status} {response.url}")
            if "/api/ds/query" in response.url:
                if response.ok:
                    query_times.append(time.monotonic())
                else:
                    errors.append(f"Datasource HTTP {response.status}")

        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: console.append(message.text) if message.type == "error" else None)
        page.on("requestfailed", lambda request: asset_errors.append(f"{request.failure} {request.url}"))
        page.on("response", record)
        start = time.monotonic()
        canonical = response["meta"]["url"]
        assert canonical.startswith(f"/d/{UID}/"), canonical
        try:
            navigation = page.goto(BASE + canonical + "?from=now-5m&to=now", timeout=60_000)
            assert navigation.ok, (navigation.status, page.url)
            expect(page.get_by_text("Actual versus predicted workload", exact=True)).to_be_visible(timeout=45_000)
        except Exception:
            page.screenshot(path=OUT / "grafana-navigation-error.png")
            (OUT / "grafana-navigation-error.txt").write_text(
                f"{page.url}\n{page.locator('body').inner_text()[:2000]}\n{errors}\n{asset_errors}\n{console}\n"
            )
            raise
        initial_render_seconds = time.monotonic() - start
        if not query_times:
            page.wait_for_event("response", predicate=lambda response: "/api/ds/query" in response.url and response.ok,
                                timeout=35_000)

        values = {}
        for title in ("Current request rate", "Predicted request rate", "Prediction availability",
                      "P95 request latency", "Failed request percentage", "JVM memory", "CPU utilization"):
            lower = {"Current request rate": 10, "Prediction availability": 1}.get(title, 0)
            values[title] = wait_query(page, expressions[title],
                                       lambda points: any(point["value"] >= lower for point in points))
        assert values["Failed request percentage"][0]["value"] == 0
        for title in ("Current replicas", "Ready replicas", "Desired replicas"):
            values[title] = wait_query(
                page, f'max_over_time({expressions[title]}[3m])',
                lambda points: any(point["value"] == 2 for point in points),
            )
        forecast_target = panels["Actual versus predicted workload"][1]["expr"]
        assert forecast_target.endswith(" offset 30s")
        values["Forecast at target time"] = wait_query(page, forecast_target, bool)
        values["Scaling events"] = wait_query(page, expressions["Scaling events"],
                                               lambda points: any(point["value"] >= 1 for point in points))
        values["Scaling mode"] = wait_query(page, expressions["Scaling mode"], bool)
        for targets in panels.values():
            for target in targets:
                query(target["expr"])  # counter series may be absent in this fixed-mode trial

        assert len(query_times) >= 2 and query_times[-1] - query_times[0] >= 8, query_times
        page.screenshot(path=OUT / "grafana-dashboard.png")
        expect(page.get_by_text("CPU utilization", exact=True)).to_be_attached(timeout=30_000)
        page.get_by_text("CPU utilization", exact=True).scroll_into_view_if_needed()
        expect(page.get_by_text("CPU utilization", exact=True)).to_be_visible()
        assert not errors, errors
        assert not [error for error in asset_errors if "/public/build/" in error], asset_errors
        evidence = {
            "grafana_version": get("/api/health")["version"],
            "chromium_version": browser.version,
            "provisioned_dashboard": UID,
            "refresh": dashboard["refresh"],
            "initial_render_seconds": round(initial_render_seconds, 2),
            "successful_browser_query_batches": len(query_times),
            "observed_query_span_seconds": round(query_times[-1] - query_times[0], 2),
            "browser_errors": errors,
            "query_samples": values,
        }
        (OUT / "grafana-validation.json").write_text(json.dumps(evidence, indent=2) + "\n")
        print(json.dumps(evidence))
        browser.close()


if __name__ == "__main__":
    main()
