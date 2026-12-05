"""Pytest suite for JobOfferGuard features and core rules."""

import os
from pathlib import Path

os.environ["USE_MOCK_DATA"] = "true"

from agent import verify_offer
from domain_reputation import check_domain_reputation
from llm import analyze_language_quality
from offer_letter_validator import validate_offer_letter_pdf
from rules import analyze_offer_rules
from salary_benchmark import benchmark_salary


def test_domain_reputation_clean_and_cached(tmp_path: Path):
    cache_file = tmp_path / "cache.json"
    clean = check_domain_reputation("zoho.com", cache_path=cache_file)
    assert clean["status"] == "clean"
    assert clean["risk_score"] == 0
    assert isinstance(clean["age_days"], int)

    scam = check_domain_reputation("zoho-careers-india.example", cache_path=cache_file)
    assert scam["status"] == "suspicious"
    assert scam["risk_score"] >= 80
    assert len(scam["reasons"]) >= 1


def test_salary_benchmark_tiers_and_risk():
    normal_intern = benchmark_salary("Backend Intern role Rs 15,000/month in Bhubaneswar")
    assert normal_intern["within_range"] is True
    assert normal_intern["risk_level"] == "low"

    scam_fresher = benchmark_salary("28 LPA fresher package! Direct joining.")
    assert scam_fresher["within_range"] is False
    assert scam_fresher["risk_level"] == "high"
    assert scam_fresher["benchmark_min"] < scam_fresher["benchmark_max"]


def test_language_quality_analysis():
    clean = analyze_language_quality(
        "Dear Candidate, following your technical interviews, we are pleased to extend an offer."
    )
    assert clean["urgency_score"] == 0
    assert clean["professionalism"] >= 7.0

    scam = analyze_language_quality(
        "URGENT!! Selected TODAY! Plz msg u r details ASAP!! PAY NOW WITHIN 2 HOURS!!!"
    )
    assert scam["urgency_score"] > 30
    assert scam["grammar_errors"] >= 2
    assert scam["professionalism"] < clean["professionalism"]


def test_offer_letter_pdf_validation():
    base = Path(__file__).resolve().parent.parent / "samples"
    legit_pdf = base / "legit_offer_sample.pdf"
    scam_pdf = base / "scam_offer_sample.pdf"

    legit_res = validate_offer_letter_pdf(legit_pdf, expected_website="https://www.zoho.com", company_name="Zoho")
    assert legit_res["valid_format"] is True
    assert legit_res["has_branding"] is True
    assert legit_res["domain_match"] is True
    assert "ZOHO" in legit_res["extracted_text"].upper()

    scam_res = validate_offer_letter_pdf(scam_pdf, expected_website="https://www.tcs.com", company_name="TCS")
    assert scam_res["domain_match"] is False
    assert len(scam_res["extracted_text"]) > 20


def test_rules_no_false_positives_and_scam_detection():
    benign = analyze_offer_rules(
        "Zoho",
        "https://www.zoho.com",
        "We do not charge any registration fee. Upload PAN card on our official HR portal during joining day onboarding.",
        "careers@zoho.com",
    )
    assert benign["rule_score"] == 100
    assert benign["red_flags"] == []

    scam = analyze_offer_rules(
        "TCS FastTrack HR",
        "https://tcs-fasttrack.example",
        "Pay Rs 2000 registration fee on WhatsApp only within 2 hours. Send Aadhaar and PAN card.",
        "hr@gmail.com",
    )
    assert scam["rule_score"] == 0
    assert len(scam["red_flags"]) >= 4


def test_end_to_end_verify_offer_mock():
    legit = verify_offer(
        "Zoho",
        "https://www.zoho.com",
        "Selected after 3 technical rounds. No fees required.",
        "careers@zoho.com",
    )
    assert legit["verdict"] == "Likely legit"
    assert "domain_reputation" in legit
    assert "salary_benchmark" in legit
    assert "language_quality" in legit
