"""FastAPI webhook endpoint (/check) for n8n and API integrations."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from agent import verify_offer

app = FastAPI(title="JobOfferGuard API", version="1.0.0")


class OfferCheckRequest(BaseModel):
    company_name: str = Field(..., min_length=1, description="Company name to verify")
    website: str = Field(default="", description="Optional company website URL")
    offer_text: str = Field(default="", description="Optional offer letter or recruiter message")
    recruiter_email: str = Field(default="", description="Optional recruiter email address")


@app.get("/health")
def health():
    return {"status": "ok", "service": "jobofferguard"}


@app.post("/check")
def check_offer(req: OfferCheckRequest):
    try:
        return verify_offer(
            company_name=req.company_name,
            website=req.website,
            offer_text=req.offer_text,
            recruiter_email=req.recruiter_email,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Verification failed: {exc}") from exc
