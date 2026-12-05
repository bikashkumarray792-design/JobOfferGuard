"""WHOIS domain age lookup with explicit status and safe fallback."""

import os
from datetime import datetime, timezone
from typing import Dict, Optional


def evaluate_domain_age(domain: str) -> Dict:
    """Return domain age, status ('live'|'mock'|'unavailable'|'failed'), and optional flag."""
    if not domain or domain.endswith(".example"):
        return {
            "age_days": None,
            "status": "unavailable",
            "note": "WHOIS skipped (no domain or .example test domain).",
            "red_flag": None,
            "green_flag": None,
            "penalty": 0,
        }

    if os.getenv("USE_MOCK_DATA", "false").lower() == "true":
        return {
            "age_days": None,
            "status": "mock",
            "note": "WHOIS skipped in mock mode.",
            "red_flag": None,
            "green_flag": None,
            "penalty": 0,
        }

    try:
        import whois

        info = whois.whois(domain)
        created = info.creation_date
        if isinstance(created, list):
            created = created[0]
        if not isinstance(created, datetime):
            return {
                "age_days": None,
                "status": "unavailable",
                "note": "WHOIS creation date not available.",
                "red_flag": None,
                "green_flag": None,
                "penalty": 0,
            }
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        age_days = max(0, (datetime.now(timezone.utc) - created).days)
    except Exception as exc:
        return {
            "age_days": None,
            "status": "failed",
            "note": f"WHOIS lookup failed: {exc}",
            "red_flag": None,
            "green_flag": None,
            "penalty": 0,
        }

    if age_days < 90:
        return {
            "age_days": age_days,
            "status": "live",
            "note": f"Live WHOIS: domain age {age_days} days.",
            "red_flag": f"Website domain ({domain}) was registered only {age_days} days ago (< 90 days).",
            "green_flag": None,
            "penalty": 25,
        }
    if age_days >= 730:
        years = age_days // 365
        return {
            "age_days": age_days,
            "status": "live",
            "note": f"Live WHOIS: domain age {years}+ years.",
            "red_flag": None,
            "green_flag": f"Website domain ({domain}) has been registered for {years}+ years.",
            "penalty": 0,
        }
    return {
        "age_days": age_days,
        "status": "live",
        "note": f"Live WHOIS: domain age {age_days} days.",
        "red_flag": None,
        "green_flag": None,
        "penalty": 0,
    }
