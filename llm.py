"""LLM synthesizer that combines rule hits, Crustdata, and Olostep into strict JSON."""

import json
import os
import re
from typing import Dict, List
import requests

_SESSION = requests.Session()


SYSTEM_PROMPT = """You are JobOfferGuard, an AI job-offer verification assistant for Indian students and freshers.
Analyze the provided rule-based signals, Crustdata company data, and Olostep web/news evidence.

Rules:
1. Return ONLY valid JSON matching the exact schema below. No markdown fences or extra text.
2. Never invent company facts or URLs. Only cite URLs present in the Olostep evidence.
3. If both Crustdata and Olostep have no data, state "no public presence found" and set confidence to "low".
4. Small startups with limited web presence and NO scam red flags must get verdict "Be careful" (not "Likely scam").
5. Reserve "Likely scam" for offers with clear fraud signals (fees/deposits, WhatsApp-only HR + free email, KYC theft, fake domain, scam reports).

Required JSON schema:
{
  "trust_score": <integer 0-100>,
  "verdict": <"Likely legit" | "Be careful" | "Likely scam">,
  "top_reasons": [{"reason": <string>, "url": <string or null>}],
  "red_flags": [<string>],
  "green_flags": [<string>],
  "questions_to_ask_recruiter": [<string>],
  "confidence": <"low" | "medium" | "high">
}
Limit top_reasons to at most 5 items."""


def _heuristic_fallback(
    company_name: str,
    rules_result: Dict,
    crustdata: Dict,
    olostep: Dict,
) -> Dict:
    """Deterministic fallback when LLM API is unavailable or disabled."""
    rule_score = rules_result["rule_score"]
    has_crust = bool(crustdata.get("found"))
    has_web = bool(olostep.get("found"))
    red_flags = list(rules_result.get("red_flags", []))
    green_flags = list(rules_result.get("green_flags", []))
    top_reasons: List[Dict] = []

    if has_crust:
        hc = crustdata.get("headcount")
        yr = crustdata.get("founded_year")
        prefix = "[Mock] " if crustdata.get("status") == "mock" else ""
        green_flags.append(
            f"{prefix}Organization profile found via Crustdata ({hc or 'N/A'} employees, founded {yr or 'N/A'})."
        )
        top_reasons.append(
            {"reason": f"{prefix}{company_name} is listed on Crustdata with {hc or 'reported'} employees.", "url": None}
        )

    for item in olostep.get("search_results", [])[:2]:
        top_reasons.append(
            {"reason": item.get("title", "Web evidence found"), "url": item.get("url") or None}
        )

    for rf in red_flags[:3]:
        top_reasons.append({"reason": rf, "url": None})

    if not has_crust and not has_web:
        top_reasons.append({"reason": "No public presence found on Crustdata or web search.", "url": None})

    # Compute heuristic LLM-equivalent score
    if red_flags:
        llm_score = max(10, rule_score - (10 if not has_crust else 0))
    elif has_crust and has_web:
        llm_score = 90
    elif has_crust or has_web:
        llm_score = 72
    else:
        llm_score = 55

    if llm_score >= 75 and not red_flags:
        verdict = "Likely legit"
    elif llm_score < 45 or len(red_flags) >= 2:
        verdict = "Likely scam"
    else:
        verdict = "Be careful"

    confidence = "high" if (has_crust and has_web) else ("medium" if (has_crust or has_web or red_flags) else "low")
    questions = [
        "Can you send the official offer letter from a verified company email domain?",
        "What are the exact interview rounds and who will be on the technical panel?",
        "Can you confirm there are zero registration, training, or equipment deposits?",
    ]

    return {
        "trust_score": int(llm_score),
        "verdict": verdict,
        "top_reasons": top_reasons[:5],
        "red_flags": red_flags,
        "green_flags": green_flags,
        "questions_to_ask_recruiter": questions,
        "confidence": confidence,
        "llm_status": "mock",
        "llm_note": "Heuristic fallback used (USE_MOCK_DATA=true or LLM_API_KEY not set).",
    }


def _extract_json(raw_text: str) -> Dict:
    """Parse JSON even if wrapped in markdown code fences."""
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


def analyze_language_quality(offer_text: str) -> Dict:
    """Analyze grammar errors, urgency patterns, and professionalism (1-10 scale)."""
    text = (offer_text or "").strip()
    if not text:
        return {"grammar_errors": 0, "urgency_score": 0, "professionalism": 7.0}

    grammar_errors = 0
    try:
        import language_tool_python  # type: ignore

        tool = language_tool_python.LanguageTool("en-US")
        grammar_errors = len(tool.check(text))
    except Exception:
        # Lightweight fallback when language_tool_python or Java is unavailable
        informal_hits = re.findall(
            r"\b(u|ur|plz|pls|msg|watspp|congratz|asap|kindly\s+pay|hurry\s+up)\b",
            text.lower(),
        )
        punctuation_hits = re.findall(r"([!?]{2,}|,{2,}|\s{2,})", text)
        grammar_errors = len(informal_hits) + len(punctuation_hits)

    urgency_hits = re.findall(
        r"\b(URGENT|TODAY|IMMEDIATELY|HURRY|LAST\s+CHANCE|EXPIRES\s+TODAY|WITHIN\s+\d+\s+HOURS?)\b",
        text,
    )
    caps_words = re.findall(r"\b[A-Z]{4,}\b", text)
    exclamations = text.count("!")
    urgency_score = min(100, len(urgency_hits) * 20 + max(0, exclamations - 1) * 10 + max(0, len(caps_words) - 2) * 5)

    informal_penalty = 1.5 if re.search(r"\b(u|ur|plz|pls|congratz|whatsapp\s+only|paytm\s+karo|bhejo)\b", text.lower()) else 0.0
    raw_prof = 9.5 - (grammar_errors * 0.6) - (urgency_score * 0.05) - informal_penalty
    professionalism = round(max(1.0, min(10.0, raw_prof)), 1)

    return {
        "grammar_errors": int(grammar_errors),
        "urgency_score": int(urgency_score),
        "professionalism": float(professionalism),
    }


def synthesize_verdict(
    company_name: str,
    website: str,
    offer_text: str,
    recruiter_email: str,
    rules_result: Dict,
    crustdata: Dict,
    olostep: Dict,
) -> Dict:
    """Call OpenAI-compatible LLM endpoint, or fall back cleanly on error."""
    use_mock = os.getenv("USE_MOCK_DATA", "false").lower() == "true"
    api_key = os.getenv("LLM_API_KEY", "").strip()
    base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()

    if use_mock or not api_key or api_key == "your_llm_api_key_here":
        return _heuristic_fallback(company_name, rules_result, crustdata, olostep)

    user_payload = {
        "company_name": company_name,
        "website": website,
        "recruiter_email": recruiter_email,
        "offer_text": offer_text[:2000],
        "rule_based_analysis": rules_result,
        "crustdata_company_data": crustdata,
        "olostep_web_evidence": olostep,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(user_payload)},
        ],
    }

    try:
        resp = _SESSION.post(f"{base_url}/chat/completions", headers=headers, json=body, timeout=8)
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        parsed = _extract_json(content)
        if "trust_score" not in parsed or "verdict" not in parsed:
            raise ValueError("Missing required keys in LLM JSON")
        parsed["llm_status"] = "live"
        parsed["llm_note"] = f"Live LLM synthesis ({model})."
        return parsed
    except Exception as exc:
        fallback = _heuristic_fallback(company_name, rules_result, crustdata, olostep)
        fallback["llm_status"] = "failed"
        fallback["llm_note"] = f"LLM call failed ({type(exc).__name__}); used heuristic fallback."
        return fallback
