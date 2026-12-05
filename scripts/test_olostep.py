"""Standalone smoke test for Olostep Search + Scrape API."""

import json
import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_URL = "https://api.olostep.com/v1/searches"
API_KEY = os.getenv("OLOSTEP_API_KEY", "").strip()

if not API_KEY or API_KEY == "your_olostep_api_key_here":
    raise SystemExit("Set OLOSTEP_API_KEY in .env before running this test.")

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
}
payload = {
    "query": "Zoho reviews scam fraud",
    "limit": 3,
    "scrape_options": {"formats": ["markdown"], "timeout": 20},
}

resp = requests.post(API_URL, headers=headers, json=payload, timeout=30)
print("Status:", resp.status_code)
try:
    print(json.dumps(resp.json(), indent=2)[:2000])
except Exception:
    print(resp.text[:2000])
