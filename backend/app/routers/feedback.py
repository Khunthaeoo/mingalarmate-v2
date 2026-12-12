from fastapi import APIRouter, HTTPException, Header, Request
from pydantic import BaseModel
from typing import Optional
import re
from app.services.supabase_client import get_supabase, get_supabase_for_user
from app.services.rate_limiter import feedback_rate_limiter

router = APIRouter(prefix="/api/feedback", tags=["Website Feedback"])

ALLOWED_CATEGORIES = {"suggestion", "bug_report", "general", "other"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SiteFeedbackRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    category: str = "general"
    message: str


@router.post("")
async def submit_site_feedback(
    req: SiteFeedbackRequest,
    request: Request,
    authorization: Optional[str] = Header(None)
):
    """
    Submits website feedback (Suggestion, Bug Report, General Feedback, Other)
    into the existing public.feedback table in Supabase.
    Supports both guests (user_id=NULL) and signed-in users.
    Protected by per-instance per-IP rate limiting (5 req/min).
    """
    feedback_rate_limiter.check(
        request,
        detail="Too many feedback submissions. Please wait a minute before submitting again."
    )
    message = (req.message or "").strip()
    if len(message) < 3:
        raise HTTPException(status_code=400, detail="Please enter a feedback message (at least 3 characters).")
    if len(message) > 4000:
        raise HTTPException(status_code=400, detail="Feedback message is too long (maximum 4000 characters).")

    category = (req.category or "general").strip().lower()
    if category not in ALLOWED_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail="Invalid feedback category. Choose suggestion, bug_report, general, or other."
        )

    name = (req.name or "").strip()[:120] or None
    email = (req.email or "").strip()[:200] or None
    if email and not EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address (or leave it blank).")

    user_id = None
    client = get_supabase()

    # If caller is signed in, attach their verified user_id and use their JWT
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "", 1).strip()
        if token:
            try:
                user_res = client.auth.get_user(token)
                if user_res and user_res.user:
                    user_id = user_res.user.id
                    client = get_supabase_for_user(token)
                    if not email and user_res.user.email:
                        email = user_res.user.email
            except Exception:
                # Fall back to guest submission if token is expired
                user_id = None

    payload = {
        "user_id": user_id,
        "name": name,
        "email": email,
        "category": category,
        "message": message,
        "comment": message,
        "status": "new"
    }

    try:
        # Use returning="minimal" so anonymous guests can INSERT under RLS
        # without requiring SELECT permission on private feedback rows.
        client.table("feedback").insert(payload, returning="minimal").execute()
        return {
            "message": "Thank you! Your feedback has been submitted successfully.",
            "category": category,
            "status": "new"
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to save feedback: {str(e)}")
