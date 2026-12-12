"""Exercise the real dashboard while the shell drives its in-cluster workload."""

import json
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

OUT = Path(sys.argv[1])
BASE = "http://127.0.0.1:18092"


def check(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(BASE + "/dashboard")
    expect(page.get_by_role("heading", name="Predictive Autoscaling for Microservices")).to_be_visible()
    expect(page.locator("#mode")).to_have_text("FIXED", timeout=20_000)
    expect(page.locator("#ready-replicas")).to_have_text("1", timeout=20_000)
    page.wait_for_function("Number(document.querySelector('#current-rate').textContent) >= 12", timeout=160_000)
    page.wait_for_function(
        """() => {
          const {actualLatest, forecastLatest} = document.querySelector('#workload-chart').dataset;
          return Number(forecastLatest) - Number(actualLatest) === 30000;
        }""",
        timeout=65_000,
    )
    expect(page.locator("#pods [data-pod-state=running]").first).to_be_visible()
    scale(2)
    expect(page.locator("#pods [data-pod-state=starting]").first).to_be_visible(timeout=150_000)
    expect(page.locator("#ready-replicas")).to_have_text("2", timeout=100_000)
    expect(page.locator("#pods [data-pod-state=running]")).to_have_count(2, timeout=20_000)
    expect(page.locator("#events")).to_contain_text("replicas not ready", timeout=20_000)
    page.screenshot(path=OUT / "dashboard-desktop.png", full_page=True)
    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_role("button", name="10 min").click()
    expect(page.get_by_role("button", name="10 min")).to_have_attribute("aria-pressed", "true")
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
    page.screenshot(path=OUT / "dashboard-mobile.png", full_page=True)
    scale(1)
    expect(page.locator("#ready-replicas")).to_have_text("1", timeout=90_000)
    expect(page.locator("#pods [data-pod-state=running]")).to_have_count(1, timeout=25_000)
    expect(page.locator("#mode")).to_have_text("FIXED", timeout=25_000)
    page.wait_for_function("""() => Number(document.querySelector('#replica-chart').dataset.readyCount) >= 3""")
    assert not errors, errors

    # Block the live status request briefly. Confirm the dashboard clears stale
    # numeric tiles and recovers on its normal polling schedule.
    page.route("**/status", lambda route: route.abort())
    expect(page.locator("#connection-text")).to_have_text("Disconnected", timeout=12_000)
    expect(page.locator("#current-rate")).to_have_text("—")
    page.unroute("**/status")
    expect(page.locator("#connection-text")).to_have_text("Connected", timeout=12_000)
    assert not errors, errors
    return {
        "latest_forecast_target_offset_seconds": 30,
        "starting_and_running_pods_seen": True,
        "ready_replica_sequence": [1, 2, 1],
        "desktop_and_390px_mobile": True,
        "disconnect_and_recovery": True,
        "browser_errors": errors,
    }


def scale(replicas):
    subprocess.run([
        "kubectl", "-n", "predictive-autoscaling", "scale",
        "deploy/order-service", f"--replicas={replicas}",
    ], check=True, timeout=12)


def main():
    with (OUT / "dashboard-port-forward.log").open("w+") as log:
        with subprocess.Popen([
            "kubectl", "-n", "predictive-autoscaling", "port-forward",
            "svc/prediction-service", "18092:8090",
        ], stdout=log, stderr=subprocess.STDOUT) as forward:
            try:
                for _ in range(40):
                    if "Forwarding from" in (OUT / "dashboard-port-forward.log").read_text():
                        break
                    if forward.poll() is not None:
                        raise RuntimeError("Dashboard port-forward exited")
                    time.sleep(0.25)
                else:
                    raise TimeoutError("Dashboard port-forward did not start")
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch()
                    page = browser.new_page(viewport={"width": 1440, "height": 1000})
                    result = check(page)
                    result["chromium_version"] = browser.version
                    browser.close()
                (OUT / "dashboard-validation.json").write_text(json.dumps(result, indent=2) + "\n")
            finally:
                forward.terminate()


if __name__ == "__main__":
    main()
