"""Streamlit UI for JobOfferGuard."""

try:
    import pandas as pd
    import streamlit as st
except ImportError as exc:
    raise SystemExit(
        f"Missing dependency ({exc}). Run 'pip install -r requirements.txt' or use start.ps1 / start.sh."
    ) from exc

from agent import verify_offer
from utils.extractor import auto_extract_entities, extract_text_from_image, extract_text_from_pdf

st.set_page_config(page_title="JobOfferGuard - Verify Any Job Offer", page_icon="🛡️", layout="wide")

PRESETS = {
    "Zoho (Legit)": {
        "company_name": "Zoho",
        "website": "https://www.zoho.com",
        "recruiter_email": "careers@zoho.com",
        "offer_text": "Congratulations! Following your 3 technical interview rounds and HR discussion, we are pleased to offer you Software Developer Trainee at Zoho Chennai. No registration or deposit fee is required.",
    },
    "Fake Fee Scam": {
        "company_name": "Zoho Global Careers India",
        "website": "https://zoho-careers-india.example",
        "recruiter_email": "hr.zohojobs@gmail.com",
        "offer_text": "Selected in 10 minutes with no interview! Package 24 LPA for freshers. Contact HR on WhatsApp only. Send Aadhaar, PAN card, and pay Rs. 1999 refundable registration fee within 2 hours to confirm your seat.",
    },
    "Small Startup": {
        "company_name": "KalingaByte Labs",
        "website": "https://kalingabytelabs.in",
        "recruiter_email": "founders@kalingabytelabs.in",
        "offer_text": "Hi, we liked your GitHub projects and would like to schedule a 45-minute technical interview for a Backend Intern role (Rs. 15,000/month stipend) in Bhubaneswar.",
    },
}

STATUS_LABELS = {
    "live": "🟢 LIVE",
    "mock": "🟡 MOCK",
    "failed": "🔴 FAILED",
    "unavailable": "⚪ UNAVAILABLE",
}

if "history" not in st.session_state:
    st.session_state["history"] = []

st.title("🛡️ JobOfferGuard")
st.markdown("**Verify any company or job offer before you say yes.**")
st.caption(
    "1. Enter offer details (or pick a **Demo Preset** / upload a **PDF or screenshot** in the sidebar) → "
    "2. Click **Verify Offer** → 3. Review the Trust Score, evidence status, and next steps. • *Guidance only, not proof.*"
)

with st.sidebar:
    st.header("Quick Start")
    st.subheader("Demo Presets")
    for label, preset in PRESETS.items():
        if st.button(label, use_container_width=True):
            for k, v in preset.items():
                st.session_state[k] = v

    st.divider()
    st.subheader("Upload Offer PDF / Screenshot")
    uploaded = st.file_uploader("Extract text automatically", type=["pdf", "png", "jpg", "jpeg", "webp"])
    if uploaded is not None and st.button("Extract Text from File", use_container_width=True):
        raw_bytes = uploaded.read()
        if uploaded.type == "application/pdf":
            extracted = extract_text_from_pdf(raw_bytes)
        else:
            extracted = extract_text_from_image(raw_bytes, mime_type=uploaded.type or "image/png")
        st.session_state["offer_text"] = extracted
        entities = auto_extract_entities(extracted)
        for k, v in entities.items():
            if v:
                st.session_state[k] = v
        st.success("Text & details extracted into the form!")

    st.divider()
    st.caption("**Pipeline:** Rules • Crustdata • Olostep • WHOIS • LLM")

with st.container(border=True):
    st.subheader("1. Enter Offer Details")
    col1, col2 = st.columns(2)
    with col1:
        company_name = st.text_input("Company Name *", key="company_name", placeholder="e.g., Zoho")
        website = st.text_input("Company Website (optional)", key="website", placeholder="https://www.zoho.com")
    with col2:
        recruiter_email = st.text_input("Recruiter Email (optional)", key="recruiter_email", placeholder="hr@company.com")

    offer_text = st.text_area(
        "Offer Letter or Recruiter Message (optional)",
        key="offer_text",
        height=140,
        placeholder="Paste the WhatsApp message, email, or upload a PDF/screenshot from the sidebar...",
    )

    verify_clicked = st.button("🔍 Verify Offer", type="primary", use_container_width=True)

if verify_clicked:
    if not company_name.strip():
        st.error("Please enter a company name before verifying.")
    else:
        with st.spinner("Checking rules, Crustdata, Olostep web evidence, WHOIS, and LLM..."):
            res = verify_offer(
                company_name=company_name,
                website=website,
                offer_text=offer_text,
                recruiter_email=recruiter_email,
            )

        st.session_state["last_result"] = res
        st.session_state["history"].insert(
            0,
            {
                "Company": res["company_name"],
                "Trust Score": f"{res['trust_score']}/100",
                "Verdict": res["verdict"],
                "Confidence": res["confidence"].upper(),
                "Red Flags": len(res["red_flags"]),
            },
        )

if "last_result" in st.session_state:
    res = st.session_state["last_result"]
    score = res["trust_score"]
    verdict = res["verdict"]
    confidence = res["confidence"].upper()

    st.divider()
    st.subheader("2. Verification Result")

    m1, m2 = st.columns(2)
    m1.metric("Trust Score", f"{score} / 100")
    m2.metric("Confidence", confidence)

    if verdict == "Likely legit":
        st.success(f"### Verdict: {verdict}")
    elif verdict == "Likely scam":
        st.error(f"### Verdict: {verdict}")
    else:
        st.warning(f"### Verdict: {verdict}")

    st.progress(score / 100)
    bd = res["score_breakdown"]
    st.caption(f"Score breakdown: Rules = {bd['rule_score']}/100 | LLM = {bd['llm_score']}/100 ({bd['weights']})")

    # Evidence source transparency (LIVE vs MOCK vs FAILED vs UNAVAILABLE)
    ev = res.get("evidence_sources", {})
    if ev:
        with st.container(border=True):
            st.markdown("**Evidence & Source Status**")
            s_cols = st.columns(2)
            for idx, (src_name, info) in enumerate(ev.items()):
                status = info.get("status", "unavailable")
                badge = STATUS_LABELS.get(status, status.upper())
                note = info.get("note", "")
                with s_cols[idx % 2]:
                    st.markdown(f"- **{src_name.title()}:** {badge}" + (f" — *{note}*" if note else ""))

            statuses = {info.get("status") for info in ev.values()}
            if "failed" in statuses:
                st.warning("One or more live integrations failed or fell back safely; confidence was lowered accordingly.")
            if "mock" in statuses:
                st.info("Mock mode is active for one or more sources. Mock results are simulated and not live web evidence.")

    st.subheader("Top Reasons & Sources")
    for item in res["top_reasons"]:
        reason = item.get("reason", "")
        url = item.get("url")
        if url:
            st.markdown(f"- {reason} ([source]({url}))")
        else:
            st.markdown(f"- {reason}")

    c_red, c_green = st.columns(2)
    with c_red:
        st.subheader("🚩 Red Flags")
        if res["red_flags"]:
            for rf in res["red_flags"]:
                st.markdown(f"- {rf}")
        else:
            st.info("No red flags detected.")

    with c_green:
        st.subheader("✅ Green Flags")
        if res["green_flags"]:
            for gf in res["green_flags"]:
                st.markdown(f"- {gf}")
        else:
            st.info("No strong green flags yet.")

    st.subheader("3. Recommended Next Steps")
    if verdict == "Likely scam":
        st.error(
            "- **Do NOT pay** any registration, training, or laptop deposit.\n"
            "- **Do NOT share** Aadhaar, PAN, bank account, or UPI details.\n"
            "- Warn classmates or your college placement cell before anyone else responds."
        )
    elif verdict == "Be careful":
        st.warning(
            "- Ask the recruiter to reply from an official company email domain.\n"
            "- Verify the company on LinkedIn/MCA and confirm a real technical interview.\n"
            "- Never pay upfront fees or share sensitive KYC documents before joining."
        )
    else:
        st.success(
            "- Verify the offer portal URL and recruiter email domain directly.\n"
            "- Confirm onboarding details through official HR channels.\n"
            "- Keep copies of all interview and offer communications."
        )

    st.subheader("💬 Questions to Ask the Recruiter")
    for q in res["questions_to_ask_recruiter"]:
        st.markdown(f"- {q}")

    st.subheader("✉️ Ready-to-Send Verification Reply")
    reply_template = (
        f"Hi,\n\nThank you for reaching out regarding the role at {res['company_name']}. "
        "Before proceeding, could you please:\n"
        "1. Share the official offer/interview invite from your corporate company email domain.\n"
        "2. Confirm the technical interview schedule and panel details.\n"
        "3. Confirm in writing that there are zero registration, training, or deposit fees.\n\n"
        "Best regards"
    )
    st.code(reply_template, language=None)

    report_text = (
        f"JOBOFFERGUARD VERIFICATION REPORT\n"
        f"=================================\n"
        f"Company: {res['company_name']}\n"
        f"Verdict: {verdict} ({score}/100) | Confidence: {confidence}\n"
        f"Breakdown: Rules {bd['rule_score']}/100 | LLM {bd['llm_score']}/100\n\n"
        f"Red Flags:\n" + ("\n".join(f"- {x}" for x in res["red_flags"]) or "- None") + "\n\n"
        f"Green Flags:\n" + ("\n".join(f"- {x}" for x in res["green_flags"]) or "- None") + "\n\n"
        f"Disclaimer: {res['disclaimer']}\n"
    )
    st.download_button(
        "⬇️ Download Safety Report (.txt)",
        data=report_text,
        file_name=f"jobofferguard_{res['company_name'].lower().replace(' ', '_')}.txt",
        mime="text/plain",
    )

    if verdict in ("Likely scam", "Be careful"):
        st.subheader("📢 1-Click Warning for Your College Group")
        flags_summary = "; ".join(res["red_flags"][:3]) if res["red_flags"] else "Limited public verification"
        warning_msg = (
            f"⚠️ JobOfferGuard Alert for {res['company_name']}\n"
            f"Verdict: {verdict} ({score}/100)\n"
            f"Why: {flags_summary}\n"
            f"Do NOT pay any registration/deposit fee or share Aadhaar/PAN before verifying.\n"
            f"({res['disclaimer']})"
        )
        st.code(warning_msg, language=None)

    with st.expander("🏢 Company Profile Data (Crustdata)"):
        st.json(res["company_profile"])

    st.info(f"**Disclaimer:** {res['disclaimer']}")

if st.session_state["history"]:
    st.divider()
    st.subheader("📊 Side-by-Side Comparison History")
    st.dataframe(pd.DataFrame(st.session_state["history"]), use_container_width=True, hide_index=True)
