"""Summarize the raw Trivy reports and enforce the image severity gate."""

import json
from pathlib import Path
import sys


SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN")


def counts(findings):
    return {
        "package_findings": len(findings),
        "distinct_cves": len({finding["VulnerabilityID"] for finding in findings
                              if finding["VulnerabilityID"].startswith("CVE-")}),
        "distinct_advisories": len({finding["VulnerabilityID"] for finding in findings}),
    }


def summarize(directory):
    receipt = dict(line.split() for line in (directory / "lightweight-images.ids").read_text().splitlines())
    images = {}
    all_findings = []
    for tag in ("order-service:lightweight", "prediction-service:lightweight"):
        report = json.loads((directory / f"{tag.split(':')[0]}.json").read_text())
        expected = receipt[tag]
        if report["Metadata"]["ImageID"] != expected or not report["Results"]:
            raise ValueError(f"Missing scan results or image identity mismatch for {tag}")
        findings = [item for result in report["Results"] for item in result.get("Vulnerabilities", [])]
        all_findings.extend(findings)
        images[tag] = {
            "image_id": expected,
            "by_severity": {severity: counts([item for item in findings if item["Severity"] == severity])
                            for severity in SEVERITIES},
            **counts(findings),
        }
    blocked = any(item["Severity"] in {"CRITICAL", "HIGH"} for item in all_findings)
    return {"scan": "COMPLETE", "images": images,
            "all_images": {"by_severity": {
                severity: counts([item for item in all_findings if item["Severity"] == severity])
                for severity in SEVERITIES}, **counts(all_findings)},
            "policy": {"blocking_severities": ["CRITICAL", "HIGH"], "result": "FAIL" if blocked else "PASS"}}


if __name__ == "__main__":
    path = Path(sys.argv[1])
    result = summarize(path)
    (path / "security-summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print("| Image | Critical | High | Medium | Low | Unknown | Distinct CVEs |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for name, image in result["images"].items():
        entries = " | ".join(str(image["by_severity"][key]["package_findings"]) for key in SEVERITIES)
        print(f"| {name} | {entries} | {image['distinct_cves']} |")
    print(f"\nScan complete. No-critical-or-high policy: **{result['policy']['result']}**.")
    sys.exit(result["policy"]["result"] != "PASS")
