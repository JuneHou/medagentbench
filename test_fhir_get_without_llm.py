#!/usr/bin/env python3
"""
Test FHIR GET requests WITHOUT any LLM to find why the server returns 400.

This script:
1. Prints the SERVER RESPONSE BODY for every 4xx/5xx (so we see why 400).
2. Tries simpler URLs step by step to isolate which part causes 400.

Run with FHIR Docker up: docker ps | grep medagentbench_fhir

Usage:
  python test_fhir_get_without_llm.py
"""

import requests
import sys
import json

FHIR_BASE = "http://localhost:8080/fhir/"


def get_and_report(label, url, headers=None):
    """Send GET and print status + body (especially for errors)."""
    print(f"\n--- {label} ---")
    print(f"URL: {url}")
    if headers:
        print(f"Headers: {headers}")
    try:
        r = requests.get(url, headers=headers, timeout=10)
    except Exception as e:
        print(f"Request failed: {e}")
        return None
    print(f"Status: {r.status_code}")
    ct = r.headers.get("Content-Type", "")
    body = r.text
    if r.status_code >= 400:
        print("Response body (server's reason for error):")
        try:
            if "json" in ct:
                print(json.dumps(r.json(), indent=2))
            else:
                print(body[:2000] if len(body) > 2000 else body)
        except Exception:
            print(body[:2000] if len(body) > 2000 else body)
    return r


def main():
    print("=" * 70)
    print("FHIR GET debugging: capture 400 response body and try simpler URLs")
    print("=" * 70)

    # 0) Metadata (should work)
    get_and_report("[0] GET /fhir/metadata (health check)", FHIR_BASE + "metadata")
    get_and_report("[0b] GET / (root)", "http://localhost:8080/")

    # 1) Observation with NO params (see if resource type is accepted)
    get_and_report(
        "[1] GET /fhir/Observation (no query params)",
        FHIR_BASE + "Observation?_format=json",
    )

    # 2) Observation with only patient
    get_and_report(
        "[2] GET Observation?patient=S1876702",
        FHIR_BASE + "Observation?patient=S1876702&_format=json",
    )

    # 3) Observation with code + patient (no _sort)
    get_and_report(
        "[3] GET Observation?code=4548-4&patient=S1876702 (no _sort)",
        FHIR_BASE + "Observation?code=4548-4&patient=S1876702&_format=json",
    )

    # 4) Full URL as in the error (with _sort)
    get_and_report(
        "[4] GET full URL (with _sort=-effectiveDateTime)",
        FHIR_BASE + "Observation?code=4548-4&patient=S1876702&_sort=-effectiveDateTime&_format=json",
    )

    # 5) With Accept header (in case server message says "use this")
    get_and_report(
        "[5] Same as [4] with Accept: application/fhir+json",
        FHIR_BASE + "Observation?code=4548-4&patient=S1876702&_sort=-effectiveDateTime&_format=json",
        headers={"Accept": "application/fhir+json"},
    )

    # 6) Try without /fhir/ in path (some servers use root)
    get_and_report(
        "[6] GET /Observation (no /fhir/ prefix)",
        "http://localhost:8080/Observation?patient=S1876702&_format=json",
    )

    # 7) Same as [4] but with _sort=-date (HAPI-compatible; what the code now rewrites to)
    get_and_report(
        "[7] GET with _sort=-date (HAPI-compatible, used after normalization)",
        FHIR_BASE + "Observation?code=4548-4&patient=S1876702&_sort=-date&_format=json",
    )

    print("\n" + "=" * 70)
    print("Summary: 400 was caused by _sort=effectiveDateTime. HAPI expects _sort=date for Observation.")
    print("MedAgentBench now rewrites _sort=-effectiveDateTime -> _sort=-date in utils._normalize_fhir_sort_for_hapi.")
    print("If [7] is 200, the fix is working.")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
