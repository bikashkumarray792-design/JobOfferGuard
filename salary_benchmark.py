"""Indian tech salary benchmarking by role and city tier."""

import re
from typing import Dict, Optional, Tuple

# Annual INR benchmarks: (min_annual_inr, max_annual_inr)
ROLE_BENCHMARKS: Dict[str, Dict[str, Tuple[int, int]]] = {
    "intern": {
        "tier-1": (120_000, 720_000),   # Rs 10k - 60k / month
        "tier-2": (60_000, 420_000),    # Rs 5k - 35k / month
        "tier-3": (36_000, 300_000),    # Rs 3k - 25k / month
    },
    "fresher": {
        "tier-1": (300_000, 1_800_000),  # 3 - 18 LPA
        "tier-2": (240_000, 1_200_000),  # 2.4 - 12 LPA
        "tier-3": (180_000, 900_000),    # 1.8 - 9 LPA
    },
    "sde": {
        "tier-1": (500_000, 2_800_000),  # 5 - 28 LPA
        "tier-2": (360_000, 1_800_000),  # 3.6 - 18 LPA
        "tier-3": (240_000, 1_200_000),  # 2.4 - 12 LPA
    },
}

TIER_1_CITIES = {"bengaluru", "bangalore", "mumbai", "delhi", "gurugram", "gurgaon", "noida", "hyderabad", "chennai", "pune"}
TIER_2_CITIES = {"bhubaneswar", "jaipur", "kochi", "indore", "chandigarh", "ahmedabad", "nagpur", "coimbatore", "lucknow", "surat", "cuttack"}


def detect_city_tier(text: str) -> str:
    lower = (text or "").lower()
    if any(c in lower for c in TIER_1_CITIES):
        return "tier-1"
    if any(c in lower for c in TIER_2_CITIES):
        return "tier-2"
    return "tier-1" if not lower.strip() else "tier-2"


def detect_role(text: str) -> str:
    lower = (text or "").lower()
    if "intern" in lower:
        return "intern"
    if "fresher" in lower or "trainee" in lower or "graduate" in lower:
        return "fresher"
    return "sde"


def parse_offered_annual_inr(text: str) -> Optional[int]:
    """Extract annual INR salary from LPA, monthly, weekly, or daily offers."""
    lower = (text or "").lower()
    lpa = re.search(r"\b(\d+(?:\.\d+)?)\s*lpa\b", lower)
    if lpa:
        return int(float(lpa.group(1)) * 100_000)

    monthly = re.search(r"(?:rs\.?|inr|₹)\s*([\d,]+)\s*/?\s*(?:month|pm|per\s+month)", lower)
    if monthly:
        return int(monthly.group(1).replace(",", "")) * 12

    weekly = re.search(r"(?:rs\.?|inr|₹)\s*([\d,]+)\s*(?:weekly|per\s+week|/\s*week)", lower)
    if weekly:
        return int(weekly.group(1).replace(",", "")) * 52

    daily = re.search(r"(?:rs\.?|inr|₹)\s*([\d,]+)\s*(?:daily|per\s+day|/\s*day)", lower)
    if daily:
        return int(daily.group(1).replace(",", "")) * 260

    return None


def benchmark_salary(offer_text: str, role: str = "", location: str = "") -> Dict:
    """Compare offered salary against Indian tech benchmarks."""
    resolved_role = role.lower().strip() if role.lower().strip() in ROLE_BENCHMARKS else detect_role(offer_text)
    tier = detect_city_tier(location or offer_text)
    bench_min, bench_max = ROLE_BENCHMARKS[resolved_role][tier]
    offered = parse_offered_annual_inr(offer_text)

    if offered is None:
        return {
            "within_range": True,
            "benchmark_min": bench_min,
            "benchmark_max": bench_max,
            "risk_level": "low",
        }

    if offered > bench_max * 1.35:
        risk_level = "high"
        within = False
    elif offered > bench_max or offered < bench_min * 0.5:
        risk_level = "medium"
        within = False
    else:
        risk_level = "low"
        within = True

    return {
        "within_range": within,
        "benchmark_min": bench_min,
        "benchmark_max": bench_max,
        "risk_level": risk_level,
    }
