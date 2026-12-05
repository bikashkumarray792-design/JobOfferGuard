# 🛡️ JobOfferGuard

**Verify any company or job offer before you say yes.**

Built for **Homingo Hack Days (Agents Track)** — helping students and freshers in India spot fake internship/job offers (registration fees, WhatsApp-only HR, fake brand domains, KYC theft) before paying or sharing sensitive documents.

> **Disclaimer:** Guidance only, not proof.

---

## Problem
Every placement season, thousands of Indian students receive fraudulent job or internship offers on WhatsApp, Telegram, or email impersonating real companies and demanding "refundable registration fees," Aadhaar/PAN copies, or instant payments.

## Solution
**JobOfferGuard** combines deterministic scam-pattern rules, live company verification (**Crustdata**), live web & review scraping (**Olostep**), and an **LLM synthesizer** into a 0–100 Trust Score, colour-coded verdict (`Likely legit`, `Be careful`, `Likely scam`), clickable source URLs, and smart questions to ask the recruiter.

---

## Architecture

```mermaid
flowchart TD
    UI["Streamlit UI (app.py)"] --> Agent["Core Agent Pipeline (agent.py)"]
    N8N["n8n Webhook / Form"] --> API["FastAPI /check (api.py)"]
    API --> Agent
    Eval["evaluate.py + CSV"] --> Agent

    Agent --> Rules["Rule-Based Detector (rules.py)"]
    Agent --> Crust["Crustdata Client (clients/crustdata.py)"]
    Agent --> Olo["Olostep Client (clients/olostep.py)"]
    LLM["LLM Synthesizer (llm.py)"] --> Scorer["50% Rules + 50% LLM"]
    Rules --> LLM
    Crust --> LLM
    Olo --> LLM
```

- **Scoring:** `50% deterministic rules + 50% LLM`
- **Graceful Degradation:** If an API fails or a small startup has no public presence, JobOfferGuard lowers confidence, notes `"no public presence found"`, and classifies clean small startups as `"Be careful"` rather than `"Likely scam"`.

---

## Setup & Launch Instructions

### Quick Start (Recommended)
**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env   # Optional: edit .env with your API keys (or keep USE_MOCK_DATA=true)
.\start.ps1                   # Starts Streamlit UI (use: .\start.ps1 api | .\start.ps1 eval)
```

**macOS / Linux:**
```bash
cp .env.example .env          # Optional: edit .env with your API keys (or keep USE_MOCK_DATA=true)
chmod +x start.sh
./start.sh                    # Starts Streamlit UI (use: ./start.sh api | ./start.sh eval)
```

---

### Manual Setup (Step-by-Step)

#### 1. Install Dependencies
**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

#### 2. Configure `.env`
Copy `.env.example` to `.env` and add your keys (never commit `.env`):
- **Windows:** `Copy-Item .env.example .env`
- **macOS / Linux:** `cp .env.example .env`

Keys in `.env`:
- `USE_MOCK_DATA=true` to run offline without live API keys (set to `false` for live APIs)
- `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` (OpenAI, Groq, or Gemini OpenAI-compatible)
- `CRUSTDATA_API_KEY` (from your Crustdata dashboard)
- `OLOSTEP_API_KEY` (from your Olostep dashboard)

#### 3. Start the Streamlit Web UI
- **Windows:** `.\.venv\Scripts\python.exe -m streamlit run app.py`
- **macOS / Linux:** `.venv/bin/python -m streamlit run app.py`

#### 4. Start the FastAPI `/check` Endpoint (for n8n)
- **Windows:** `.\.venv\Scripts\python.exe -m uvicorn api:app --host 0.0.0.0 --port 8000`
- **macOS / Linux:** `.venv/bin/python -m uvicorn api:app --host 0.0.0.0 --port 8000`

#### 5. Run Evaluation & Tests
- **Windows:**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests\
  .\.venv\Scripts\python.exe scripts\test_rules.py
  .\.venv\Scripts\python.exe evaluate.py
  ```
- **macOS / Linux:**
  ```bash
  .venv/bin/python -m pytest tests/
  .venv/bin/python scripts/test_rules.py
  .venv/bin/python evaluate.py
  ```

### Verification Features
- **Domain Age & Reputation (`domain_reputation.py`)**: Checks WHOIS domain age, optional VirusTotal domain risk (`VIRUSTOTAL_API_KEY`), and a local scam-domain JSON cache (`data/scam_domains_cache.json`).
- **Salary Benchmarking (`salary_benchmark.py`)**: Compares offered compensation against Indian tech role benchmarks (`Intern`, `Fresher`, `SDE`) across Tier-1/Tier-2/Tier-3 cities.
- **Language Quality Analysis (`llm.py`)**: Scores grammar, urgency patterns, and professionalism (`1–10`) using `language_tool_python` (with a zero-Java fallback).
- **Offer Letter PDF Validator (`offer_letter_validator.py`)**: Extracts PDF text via `pypdf` and checks letterhead/branding, signature/date formatting, and domain matching.

#### 6. Test Partner APIs Individually (Optional)
- **Windows:** `.\.venv\Scripts\python.exe scripts\test_crustdata.py` and `.\.venv\Scripts\python.exe scripts\test_olostep.py`
- **macOS / Linux:** `.venv/bin/python scripts/test_crustdata.py` and `.venv/bin/python scripts/test_olostep.py`

---

## Evaluation Results

> **Note:** The results below are from a **small, synthetic/mock-mode evaluation** (`USE_MOCK_DATA=true`, 35 rows) and are **not evidence of real-world accuracy**. JobOfferGuard is a hackathon prototype and is **not production-ready**.

| Metric | Value (Mock Mode) |
|---|---|
| Dataset Size | 35 (`20 legit`, `12 suspicious`, `3 legit_but_small`) |
| Overall Accuracy | 35/35 (100.0%) |
| Macro F1 | 100.0% |
| Balanced Accuracy | 100.0% |
| False Positives (`legit` -> `Likely scam`) | 0 |

Outputs are saved to `evaluation_outputs/` with timestamps so existing result files are never overwritten accidentally.

---

## n8n Automation
Import `n8n/offercheck_workflow.json` into n8n:
1. **Offer Webhook** (`POST /webhook/offercheck`) receives `{company_name, website, offer_text, recruiter_email}`.
2. **Call JobOfferGuard API** sends a `POST` request to `http://host.docker.internal:8000/check` (or `http://localhost:8000/check` if n8n runs natively).
3. **Send Telegram Alert** formats the verdict, trust score, red flags, and disclaimer to your Telegram chat.

---

## Limitations & Future Work
- **Limitations:** Guidance only, not legal proof; newly registered domains without WHOIS age checks may still need manual verification.
- **Future Work:** WHOIS domain-age lookup, WhatsApp bot integration, and crowdsourced scam-domain blocklist.

## Tools & Credits
- **Crustdata** — Company enrichment (headcount, founded year, funding, leadership, location)
- **Olostep** — Web search & Markdown scraping for careers, reviews, and fraud reports
- **n8n** — Automated webhook-to-Telegram alert workflow
- **Streamlit & FastAPI** — Interactive UI and webhook API
