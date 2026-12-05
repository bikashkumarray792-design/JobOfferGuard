"""Extract text from uploaded offer PDFs and screenshots."""

import base64
import io
import os
import re
from typing import Dict
import requests


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract readable text from an uploaded PDF offer letter."""
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(file_bytes))
        pages = [page.extract_text() or "" for page in reader.pages[:5]]
        return "\n".join(pages).strip()
    except Exception as exc:
        return f"[PDF extraction error: {exc}]"


def extract_text_from_image(file_bytes: bytes, mime_type: str = "image/png") -> str:
    """Extract offer text from a screenshot using an OpenAI-compatible vision model."""
    api_key = os.getenv("LLM_API_KEY", "").strip()
    base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    vision_model = os.getenv("LLM_VISION_MODEL", "llama-3.2-11b-vision-preview").strip()

    if not api_key or api_key == "your_llm_api_key_here":
        return "[Screenshot uploaded: add LLM_API_KEY in .env to auto-extract text, or paste the text below.]"

    b64 = base64.b64encode(file_bytes).decode("utf-8")
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = {
        "model": vision_model,
        "temperature": 0.0,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "Transcribe all text from this job offer or recruiter chat screenshot verbatim. Return only the extracted text.",
                    },
                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                ],
            }
        ],
    }

    try:
        resp = requests.post(f"{base_url}/chat/completions", headers=headers, json=body, timeout=25)
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        return f"[Screenshot OCR unavailable: {exc}. Please paste the message text manually.]"


def auto_extract_entities(text: str) -> Dict[str, str]:
    """Extract recruiter email, website URL, and likely company name from offer text."""
    raw = (text or "").strip()
    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw)
    email = email_match.group(0) if email_match else ""

    url_match = re.search(r"https?://[^\s|]+|(?:[a-z0-9-]+\.)+(?:com|in|org|io|co|net|club|example)\b", raw, re.I)
    website = url_match.group(0).rstrip(".,;)") if url_match else ""
    if website and "@" in raw and website in email:
        # Avoid mistaking free email domain for company website
        website = ""

    company = ""
    header_match = re.search(r"(?:OFFER\s+(?:LETTER|OF\s+EMPLOYMENT)\s*[-–:]\s*)([A-Za-z0-9 &.,]+)", raw, re.I)
    if header_match:
        company = header_match.group(1).strip().splitlines()[0].strip()

    return {"company_name": company, "website": website, "recruiter_email": email}
