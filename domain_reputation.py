"""Domain age, VirusTotal reputation, and local scam-domain cache."""

import json
import os
from pathlib import Path
from typing import Dict, List
import requests

from clients.whois_check import evaluate_domain_age

DEFAULT_CACHE_PATH = Path(__file__).parent / "data" / "scam_domains_cache.json"

SEED_SCAM_DOMAINS = {
    "zoho-careers-india.example": {"risk_score": 90, "reason": "Known fake brand-impersonation test domain."},
    "tcs-fasttrack.example": {"risk_score": 95, "reason": "Known fake TCS recruitment test domain."},
    "infosys-jobs-portal.example": {"risk_score": 90, "reason": "Known fake Infosys recruitment test domain."},
}


def _load_cache(cache_path: Path = DEFAULT_CACHE_PATH) -> Dict[str, Dict]:
    if cache_path.exists():
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return dict(SEED_SCAM_DOMAINS)


def _save_cache(cache: Dict[str, Dict], cache_path: Path = DEFAULT_CACHE_PATH) -> None:
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    except Exception:
        pass


def _query_virustotal(domain: str) -> Dict:
    """Query VirusTotal v3 domain endpoint when VIRUSTOTAL_API_KEY is set and not in mock mode."""
    if os.getenv("USE_MOCK_DATA", "false").lower() == "true":
        return {"checked": False, "malicious": 0, "suspicious": 0}
    api_key = os.getenv("VIRUSTOTAL_API_KEY", "").strip()
    if not api_key or api_key == "your_virustotal_api_key_here":
        return {"checked": False, "malicious": 0, "suspicious": 0}

    try:
        resp = requests.get(
            f"https://www.virustotal.com/api/v3/domains/{domain}",
            headers={"x-apikey": api_key},
            timeout=10,
        )
        resp.raise_for_status()
        stats = resp.json().get("data", {}).get("attributes", {}).get("last_analysis_stats", {})
        return {
            "checked": True,
            "malicious": int(stats.get("malicious", 0)),
            "suspicious": int(stats.get("suspicious", 0)),
        }
    except Exception:
        return {"checked": False, "malicious": 0, "suspicious": 0}


def check_domain_reputation(
    domain: str,
    cache_path: Path = DEFAULT_CACHE_PATH,
    whois_info: Dict | None = None,
) -> Dict:
    """Return domain reputation: {status, age_days, risk_score, reasons}."""
    clean = (domain or "").strip().lower().removeprefix("www.")
    if not clean:
        return {"status": "clean", "age_days": 0, "risk_score": 0, "reasons": []}

    reasons: List[str] = []
    risk_score = 0
    status = "clean"

    cache = _load_cache(cache_path)
    if clean in cache:
        entry = cache[clean]
        risk_score = max(risk_score, int(entry.get("risk_score", 80)))
        reasons.append(entry.get("reason", f"Domain '{clean}' found in local scam domain cache."))
        status = "suspicious"

    whois_data = whois_info if whois_info is not None else evaluate_domain_age(clean)
    age_days = whois_data.get("age_days")
    age_days_int = int(age_days) if isinstance(age_days, int) else 0

    if isinstance(age_days, int) and age_days < 90:
        risk_score = max(risk_score, 60)
        reasons.append(f"Domain '{clean}' is newly registered ({age_days} days old).")
        if status == "clean":
            status = "new"

    vt = _query_virustotal(clean)
    if vt["checked"] and (vt["malicious"] > 0 or vt["suspicious"] > 0):
        vt_risk = min(100, (vt["malicious"] * 25) + (vt["suspicious"] * 10))
        risk_score = max(risk_score, vt_risk)
        reasons.append(
            f"VirusTotal flagged '{clean}' ({vt['malicious']} malicious, {vt['suspicious']} suspicious)."
        )
        status = "suspicious"
        cache[clean] = {"risk_score": risk_score, "reason": reasons[-1]}
        _save_cache(cache, cache_path)

    return {
        "status": status,
        "age_days": age_days_int,
        "risk_score": risk_score,
        "reasons": reasons,
    }
