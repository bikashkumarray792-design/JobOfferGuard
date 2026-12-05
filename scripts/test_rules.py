"""Focused unit tests for red-flag rules and edge cases."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["USE_MOCK_DATA"] = "true"

from rules import analyze_offer_rules


def run_tests() -> None:
    cases = [
        (
            "Benign post-offer onboarding KYC",
            analyze_offer_rules(
                "Zoho",
                "https://www.zoho.com",
                "After accepting the offer, please upload your PAN card and bank account number on our official HR portal during joining day onboarding for payroll.",
                "careers@zoho.com",
            ),
            0,
            100,
        ),
        (
            "Explicit 'do not charge' negated fee",
            analyze_offer_rules(
                "Infosys",
                "https://www.infosys.com",
                "We do not charge any registration fee or security deposit. Candidates are never charged a processing fee.",
                "talent@infosys.com",
            ),
            0,
            100,
        ),
        (
            "Explicit 'no registration or training fee'",
            analyze_offer_rules(
                "Wipro",
                "https://www.wipro.com",
                "There is no registration or training fee for selected freshers.",
                "careers@wipro.com",
            ),
            0,
            100,
        ),
        (
            "Mixed scam with 'no hidden charges' + actual fee",
            analyze_offer_rules(
                "FakeTech",
                "https://faketech.example",
                "No hidden charges! Pay Rs 1500 registration fee within 2 hours.",
                "hr@gmail.com",
            ),
            3,
            0,
        ),
        (
            "Clear scam with upfront Aadhaar + WhatsApp + fee",
            analyze_offer_rules(
                "TCS FastTrack",
                "https://tcs-fasttrack.example",
                "Selected in 10 minutes with no interview. Contact on WhatsApp only. Send Aadhaar and PAN card with Rs 2000 refundable deposit.",
                "hr@gmail.com",
            ),
            5,
            0,
        ),
    ]

    for name, res, min_flags, expected_score in cases:
        flags = len(res["red_flags"])
        score = res["rule_score"]
        if min_flags == 0:
            assert flags == 0 and score == expected_score, f"{name} failed: flags={res['red_flags']} score={score}"
        else:
            assert flags >= min_flags and score <= 25, f"{name} failed: flags={res['red_flags']} score={score}"
        print(f"PASS: {name} -> score={score}, flags={flags}")


if __name__ == "__main__":
    run_tests()
    print("All focused rule tests passed.")
