"""Deterministic rule-based red-flag detector for job & internship offers."""

import re
from typing import Dict, List, Optional
from urllib.parse import urlparse

from clients.whois_check import evaluate_domain_age
from domain_reputation import check_domain_reputation
from salary_benchmark import benchmark_salary

FREE_EMAIL_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "yahoo.co.in",
    "hotmail.com",
    "outlook.com",
    "live.com",
    "rediffmail.com",
    "protonmail.com",
    "proton.me",
    "icloud.com",
}

SUSPICIOUS_TLDS = (".example", ".xyz", ".top", ".click", ".tk", ".ml", ".ga", ".cf")


def _extract_domain(url_or_email: str) -> str:
    """Extract normalized domain from a URL or email address."""
    value = (url_or_email or "").strip().lower()
    if not value:
        return ""
    if "@" in value:
        return value.split("@", 1)[1].strip()
    if not value.startswith(("http://", "https://")):
        value = "https://" + value
    host = urlparse(value).netloc.split(":")[0]
    return host.removeprefix("www.")


NEGATED_FEE_RE = re.compile(
    r"\b(no|zero|without|never\s+(?:ask|asked|charge|charged|require|required)|"
    r"do\s+not\s+(?:ask|charge|require)|don't\s+(?:ask|charge|require)|"
    r"free\s+of|not\s+required)\b"
)
BENIGN_ONBOARDING_RE = re.compile(
    r"\b(onboarding|joining\s+day|post[- ]joining|post[- ]offer|after\s+accepting|"
    r"payroll|hr\s+portal|official\s+portal|background\s+verification)\b"
)


def _has_unnegated_fee(text_lower: str, fee_pattern: str) -> bool:
    """Detect fee requests per clause while avoiding false positives on negated fee statements."""
    for clause in re.split(r"[.!?\n;]+", text_lower):
        if re.search(fee_pattern, clause) and not NEGATED_FEE_RE.search(clause):
            return True
    return False


def _has_suspicious_kyc_request(text_lower: str) -> bool:
    """Flag upfront KYC/bank requests, ignoring benign post-offer onboarding instructions."""
    kyc_re = r"\b(aadhaar|aadhar|pan\s+card|bank\s+account\s+number|ifsc|upi\s+id|send\s+kyc)\b"
    action_re = r"\b(send|share|submit|upload|pay|transfer)\b"
    informal_re = r"\b(whatsapp|telegram|upi|fee|deposit|urgent|within\s+\d+\s+(?:hour|hr|min))\b"

    for clause in re.split(r"[.!?\n;]+", text_lower):
        if re.search(kyc_re, clause) and re.search(action_re, clause):
            if BENIGN_ONBOARDING_RE.search(clause) and not re.search(informal_re, clause):
                continue
            return True
    return False


def analyze_offer_rules(
    company_name: str,
    website: Optional[str] = "",
    offer_text: Optional[str] = "",
    recruiter_email: Optional[str] = "",
) -> Dict:
    """Run 8 deterministic scam checks and return rule_score (0-100) + flags."""
    text = (offer_text or "").strip()
    text_lower = text.lower()
    email = (recruiter_email or "").strip().lower()
    site_domain = _extract_domain(website or "")
    email_domain = _extract_domain(email)

    red_flags: List[str] = []
    green_flags: List[str] = []
    penalty = 0

    # 1. Fee / deposit / processing charge
    fee_pattern = (
        r"\b(registration\s+fee|security\s+deposit|processing\s+charge|processing\s+fee|"
        r"training\s+fee|laptop\s+deposit|verification\s+fee|pay\s+(?:rs\.?|inr|₹)\s*\d+|"
        r"refundable\s+deposit|joining\s+fee)\b"
    )
    if text_lower and _has_unnegated_fee(text_lower, fee_pattern):
        red_flags.append("Asks you to pay a registration fee, security deposit, or processing charge.")
        penalty += 45

    # 2. WhatsApp / Telegram-only contact
    messaging_hit = re.search(
        r"\b(whatsapp\s+only|only\s+on\s+whatsapp|contact\s+(?:us\s+)?on\s+telegram|"
        r"message\s+on\s+telegram|wa\.me/|t\.me/)\b",
        text_lower,
    )
    if messaging_hit:
        red_flags.append("Uses WhatsApp/Telegram-only communication instead of official channels.")
        penalty += 25

    # 3. Free email domain for HR
    if email_domain in FREE_EMAIL_DOMAINS:
        red_flags.append(f"Recruiter uses a free email domain ({email_domain}) instead of a company domain.")
        penalty += 25
    elif email_domain:
        green_flags.append(f"Recruiter email uses a custom domain ({email_domain}).")

    # 4. Unrealistic salary for a fresher / intern
    unrealistic_lpa = re.search(r"\b([3-9]\d|\d{3})\s*lpa\b", text_lower)
    unrealistic_intern = (
        ("intern" in text_lower or "fresher" in text_lower)
        and re.search(r"(?:rs\.?|inr|₹)\s*([89]\d{4}|\d{6,})\s*/?\s*(?:month|pm|week)", text_lower)
    )
    easy_money = re.search(r"\bearn\s+(?:rs\.?|inr|₹)\s*\d{4,}\s*(?:daily|per\s+day|weekly|per\s+week)\b", text_lower)
    if unrealistic_lpa or unrealistic_intern or easy_money:
        red_flags.append("Promises unusually high compensation for a fresher/intern role.")
        penalty += 20

    # 5. No interview / instant selection
    if re.search(
        r"\b(no\s+interview|without\s+interview|selected\s+in\s+\d+\s+minutes|"
        r"instant\s+offer|direct\s+joining\s+without\s+interview|guaranteed\s+placement)\b",
        text_lower,
    ):
        red_flags.append("Claims direct selection without a standard interview process.")
        penalty += 25

    # 6. Urgency pressure
    if re.search(
        r"\b(pay\s+within\s+\d+\s+(?:hour|hours|hr|hrs|min|minutes)|"
        r"offer\s+expires\s+today|last\s+chance\s+to\s+pay|limited\s+slots\s+pay\s+now|"
        r"urgent\s+deposit)\b",
        text_lower,
    ):
        red_flags.append("Creates artificial urgency or time pressure to respond/pay.")
        penalty += 20

    # 7. Sensitive KYC / bank details requested upfront
    if text_lower and _has_suspicious_kyc_request(text_lower):
        red_flags.append("Asks for sensitive ID or bank details (Aadhaar/PAN/account/UPI) upfront.")
        penalty += 25

    # 8. Brand / domain mismatch or suspicious domain
    if site_domain and email_domain and email_domain not in FREE_EMAIL_DOMAINS:
        if site_domain != email_domain and not email_domain.endswith("." + site_domain):
            red_flags.append(f"Recruiter email domain ({email_domain}) does not match website ({site_domain}).")
            penalty += 25
        else:
            green_flags.append("Recruiter email domain matches the company website.")

    if site_domain and site_domain.endswith(SUSPICIOUS_TLDS):
        red_flags.append(f"Company website uses an unusual or unverified domain ({site_domain}).")
        penalty += 20

    # 9. Hinglish / localized Indian WhatsApp scam phrases
    hinglish_pattern = (
        r"\b(fee\s+bhejo|fees\s+bhejo|turant\s+join|paytm\s+karo|gpay\s+karo|"
        r"phonepe\s+karo|100%\s+job\s+guarantee|ghar\s+baithe\s+kamaye|daily\s+payout)\b"
    )
    if text_lower and re.search(hinglish_pattern, text_lower):
        red_flags.append("Contains common Hinglish/WhatsApp job-scam phrases (instant pay/guaranteed job).")
        penalty += 30

    # 10. Live WHOIS domain age check (skipped in mock mode and .example domains)
    whois_status = {"status": "unavailable", "note": "No website domain provided."}
    domain_reputation = {"status": "clean", "age_days": 0, "risk_score": 0, "reasons": []}
    if site_domain:
        whois_res = evaluate_domain_age(site_domain)
        whois_status = {"status": whois_res.get("status", "unavailable"), "note": whois_res.get("note", "")}
        if whois_res["red_flag"]:
            red_flags.append(whois_res["red_flag"])
            penalty += whois_res["penalty"]
        elif whois_res["green_flag"]:
            green_flags.append(whois_res["green_flag"])

        domain_reputation = check_domain_reputation(site_domain, whois_info=whois_res)
        if domain_reputation["status"] == "suspicious":
            for reason in domain_reputation["reasons"]:
                if reason not in red_flags:
                    red_flags.append(reason)
            penalty += 20

    # 11. Salary benchmarking check for Indian tech roles
    salary_info = benchmark_salary(offer_text or "")
    if text_lower and salary_info["risk_level"] == "high":
        flag_msg = "Offered compensation is far above typical Indian tech benchmarks for this role."
        if not any("unusually high compensation" in rf.lower() for rf in red_flags):
            red_flags.append(flag_msg)
            penalty += 20

    # Positive check if offer text is provided and clean
    if text_lower and not red_flags:
        green_flags.append("No common job-scam red flags detected in the offer text.")

    rule_score = max(0, min(100, 100 - penalty))
    return {
        "rule_score": rule_score,
        "red_flags": red_flags,
        "green_flags": green_flags,
        "site_domain": site_domain,
        "email_domain": email_domain,
        "whois_status": whois_status,
        "domain_reputation": domain_reputation,
        "salary_benchmark": salary_info,
    }
