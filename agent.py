"""Core JobOfferGuard agent pipeline: rules + Crustdata + Olostep + LLM (50/50)."""

from concurrent.futures import ThreadPoolExecutor
from typing import Dict
from dotenv import load_dotenv

from rules import analyze_offer_rules
from clients.crustdata import fetch_company_data
from clients.olostep import fetch_web_evidence
from llm import analyze_language_quality, synthesize_verdict

load_dotenv()

DISCLAIMER = "Guidance only, not proof."


def _dedupe(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def _lower_confidence(level: str) -> str:
    order = {"high": "medium", "medium": "low", "low": "low"}
    return order.get(level, "low")


def verify_offer(
    company_name: str,
    website: str = "",
    offer_text: str = "",
    recruiter_email: str = "",
) -> Dict:
    """Run full JobOfferGuard verification pipeline and return structured JSON."""
    company_name = (company_name or "").strip()
    if not company_name:
        raise ValueError("company_name is required")

    # 1-3. Run rules/WHOIS, Crustdata, Olostep, and language analysis in parallel
    with ThreadPoolExecutor(max_workers=4) as pool:
        f_rules = pool.submit(
            analyze_offer_rules,
            company_name=company_name,
            website=website,
            offer_text=offer_text,
            recruiter_email=recruiter_email,
        )
        f_crust = pool.submit(fetch_company_data, company_name=company_name, website=website)
        f_olo = pool.submit(fetch_web_evidence, company_name=company_name, website=website)
        f_lang = pool.submit(analyze_language_quality, offer_text)

        rules_result = f_rules.result()
        crustdata = f_crust.result()
        olostep = f_olo.result()
        lang_quality = f_lang.result()

    # 4. LLM synthesis
    llm_result = synthesize_verdict(
        company_name=company_name,
        website=website,
        offer_text=offer_text,
        recruiter_email=recruiter_email,
        rules_result=rules_result,
        crustdata=crustdata,
        olostep=olostep,
    )

    # 5. 50% rules + 50% LLM scoring
    rule_score = int(rules_result["rule_score"])
    llm_score = int(max(0, min(100, llm_result.get("trust_score", rule_score))))
    combined_score = round(0.5 * rule_score + 0.5 * llm_score)

    no_public_presence = (not crustdata.get("found")) and (not olostep.get("found"))
    red_flags = _dedupe(list(rules_result.get("red_flags", [])) + list(llm_result.get("red_flags", [])))
    green_flags = _dedupe(list(rules_result.get("green_flags", [])) + list(llm_result.get("green_flags", [])))
    top_reasons = list(llm_result.get("top_reasons", []))[:5]
    confidence = llm_result.get("confidence", "medium")

    if no_public_presence:
        # Protect small startups: no public presence without scam flags -> "Be careful", never "Likely legit"
        if not rules_result.get("red_flags"):
            combined_score = min(combined_score, 65)
        confidence = "low"
        if not any("no public presence" in str(r).lower() for r in top_reasons):
            top_reasons = ([{"reason": "No public presence found on Crustdata or web search.", "url": None}] + top_reasons)[:5]

    evidence_sources = {
        "crustdata": {"status": crustdata.get("status", "mock"), "note": crustdata.get("note", "")},
        "olostep": {"status": olostep.get("status", "mock"), "note": olostep.get("note", "")},
        "whois": rules_result.get("whois_status", {"status": "unavailable", "note": "No domain provided."}),
        "llm": {"status": llm_result.get("llm_status", "mock"), "note": llm_result.get("llm_note", "")},
    }

    integration_warnings: list[str] = []
    for name, info in evidence_sources.items():
        if info["status"] == "failed":
            confidence = _lower_confidence(confidence)
            integration_warnings.append(f"{name.upper()} failed: {info['note']}")
        elif info["status"] == "mock":
            integration_warnings.append(f"{name.upper()} used mock data (not live evidence).")

    if combined_score >= 75 and len(rules_result.get("red_flags", [])) == 0:
        verdict = "Likely legit"
    elif combined_score < 45:
        verdict = "Likely scam"
    else:
        verdict = "Be careful"

    return {
        "company_name": company_name,
        "trust_score": combined_score,
        "verdict": verdict,
        "confidence": confidence,
        "top_reasons": top_reasons,
        "red_flags": red_flags,
        "green_flags": green_flags,
        "questions_to_ask_recruiter": llm_result.get("questions_to_ask_recruiter", [])[:5],
        "score_breakdown": {
            "rule_score": rule_score,
            "llm_score": llm_score,
            "weights": "50% rules + 50% LLM",
        },
        "domain_reputation": rules_result.get("domain_reputation", {}),
        "salary_benchmark": rules_result.get("salary_benchmark", {}),
        "language_quality": lang_quality,
        "evidence_sources": evidence_sources,
        "integration_warnings": integration_warnings,
        "company_profile": crustdata,
        "web_evidence_count": len(olostep.get("search_results", [])),
        "disclaimer": DISCLAIMER,
    }


if __name__ == "__main__":
    import json

    sample = verify_offer(
        company_name="Zoho",
        website="https://www.zoho.com",
        offer_text="Selected for Software Developer role after 3 technical rounds. No fees.",
        recruiter_email="careers@zoho.com",
    )
    print(json.dumps(sample, indent=2))
