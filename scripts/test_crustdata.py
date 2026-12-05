"""Standalone smoke test for Crustdata Company Enrichment API."""

import json
import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_URL = "https://api.crustdata.com/company/enrich"
API_KEY = os.getenv("CRUSTDATA_API_KEY", "").strip()

if not API_KEY or API_KEY == "your_crustdata_api_key_here":
    raise SystemExit("Set CRUSTDATA_API_KEY in .env before running this test.")

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
    "x-api-version": "2025-11-01",
}
payload = {
    "domains": ["zoho.com"],
    "fields": ["basic_info", "headcount", "funding"],
}

resp = requests.post(API_URL, headers=headers, json=payload, timeout=20)
print("Status:", resp.status_code)
try:
    print(json.dumps(resp.json(), indent=2)[:2000])
except Exception:
    print(resp.text[:2000])
