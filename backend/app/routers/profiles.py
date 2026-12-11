from fastapi import APIRouter, HTTPException, Header, UploadFile, File
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
import time
import httpx
from app.config import settings
from app.services.supabase_client import get_supabase, get_supabase_for_user
from app.routers.events import compute_event_status

router = APIRouter(prefix="/api/profiles", tags=["Student Profiles"])

ALLOWED_AVATAR_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}
MAX_AVATAR_BYTES = 2 * 1024 * 1024  # 2 MB


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    preferred_language: Optional[str] = None
    nationality: Optional[str] = None
    university: Optional[str] = None
    department: Optional[str] = None
    academic_year: Optional[str] = None
    bio: Optional[str] = None
    languages: Optional[List[str]] = None
    social_links: Optional[Dict[str, str]] = None
    privacy_settings: Optional[Dict[str, bool]] = None


def verify_authenticated_user(authorization: Optional[str]):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required. Please sign in.")
    token = authorization.replace("Bearer ", "", 1).strip()
    if not token:
        raise HTTPException(status_code=401, detail="Authentication token is missing.")
    try:
        user_res = get_supabase().auth.get_user(token)
        if not user_res or not user_res.user:
            raise HTTPException(status_code=401, detail="Invalid or expired session token.")
        return user_res.user, token
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")


@router.get("/me")
async def get_my_profile(authorization: Optional[str] = Header(None)):
    """
    Fetches the authenticated student's full profile from public.profiles,
    including their read-only auth email address.
    """
    user, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)
    try:
        res = user_client.table("profiles").select("*").eq("id", user.id).single().execute()
        profile = dict(res.data or {})
        profile["email"] = user.email or profile.get("email")
        return profile
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to load profile: {str(e)}")


@router.put("/me")
async def update_my_profile(
    req: ProfileUpdateRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Updates ONLY the authenticated user's own profile in public.profiles.
    Email and role are strictly excluded and cannot be modified here.
    """
    user, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)

    update_data: Dict[str, Any] = {}
    if req.full_name is not None:
        clean_name = req.full_name.strip()
        if not clean_name:
            raise HTTPException(status_code=400, detail="Display name cannot be empty.")
        update_data["full_name"] = clean_name[:120]
    if req.preferred_language is not None:
        if req.preferred_language not in ("en", "my", "zh"):
            raise HTTPException(status_code=400, detail="Preferred language must be en, my, or zh.")
        update_data["preferred_language"] = req.preferred_language
    if req.nationality is not None:
        update_data["nationality"] = req.nationality.strip()[:100] or None
    if req.university is not None:
        update_data["university"] = req.university.strip()[:160] or None
    if req.department is not None:
        update_data["department"] = req.department.strip()[:160] or None
    if req.academic_year is not None:
        update_data["academic_year"] = req.academic_year.strip()[:60] or None
    if req.bio is not None:
        update_data["bio"] = req.bio.strip()[:600] or None
    if req.languages is not None:
        cleaned_langs = [lang.strip()[:40] for lang in req.languages if lang and lang.strip()]
        update_data["languages"] = cleaned_langs[:10]
    if req.social_links is not None:
        allowed_keys = {"facebook", "instagram", "linkedin", "github", "website"}
        cleaned_social = {}
        for k, v in req.social_links.items():
            if k in allowed_keys and isinstance(v, str) and v.strip():
                val = v.strip()[:300]
                if not (val.startswith("http://") or val.startswith("https://")):
                    val = "https://" + val
                cleaned_social[k] = val
        update_data["social_links"] = cleaned_social
    if req.privacy_settings is not None:
        allowed_priv = {"show_bio", "show_nationality", "show_social_links", "show_university"}
        update_data["privacy_settings"] = {
            k: bool(v) for k, v in req.privacy_settings.items() if k in allowed_priv
        }

    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()

    try:
        res = user_client.table("profiles").update(update_data).eq("id", user.id).execute()
        updated = res.data[0] if res.data else {}
        return {"message": "Profile updated successfully.", "profile": updated}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to update profile: {str(e)}")


@router.post("/me/avatar")
async def upload_my_avatar(
    file: UploadFile = File(...),
    authorization: Optional[str] = Header(None)
):
    """
    Uploads or replaces the authenticated user's profile picture in Supabase Storage
    bucket 'avatars' under path '<user_id>/avatar_<ts>.<ext>' using the user's own JWT.
    Validates JPG/PNG/WebP and max size 2 MB.
    """
    user, token = verify_authenticated_user(authorization)

    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_AVATAR_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Invalid image format. Only JPG, PNG, and WebP files are allowed."
        )

    img_bytes = await file.read()
    if len(img_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(img_bytes) > MAX_AVATAR_BYTES:
        raise HTTPException(status_code=400, detail="Image is too large. Maximum allowed size is 2 MB.")

    ext = ALLOWED_AVATAR_TYPES[content_type]
    object_path = f"{user.id}/avatar_{int(time.time())}.{ext}"
    storage_headers = {
        "apikey": settings.SUPABASE_ANON_KEY,
        "Authorization": f"Bearer {token}",
        "Content-Type": content_type,
        "x-upsert": "true"
    }

    user_client = get_supabase_for_user(token)

    # Check existing avatar_path so we can clean up the old file after upload
    old_path = None
    try:
        cur = user_client.table("profiles").select("avatar_path").eq("id", user.id).single().execute()
        if cur.data:
            old_path = cur.data.get("avatar_path")
    except Exception:
        pass

    upload_url = f"{settings.SUPABASE_URL}/storage/v1/object/avatars/{object_path}"
    async with httpx.AsyncClient(timeout=20.0) as client:
        up_res = await client.post(upload_url, headers=storage_headers, content=img_bytes)
        if up_res.status_code not in (200, 201):
            raise HTTPException(
                status_code=400,
                detail=f"Storage upload failed ({up_res.status_code}): {up_res.text}"
            )

        # Clean up previous avatar object if one existed
        if old_path and old_path != object_path:
            del_url = f"{settings.SUPABASE_URL}/storage/v1/object/avatars/{old_path}"
            await client.delete(del_url, headers={
                "apikey": settings.SUPABASE_ANON_KEY,
                "Authorization": f"Bearer {token}"
            })

    public_url = f"{settings.SUPABASE_URL}/storage/v1/object/public/avatars/{object_path}"

    try:
        res = user_client.table("profiles").update({
            "avatar_url": public_url,
            "avatar_path": object_path,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }).eq("id", user.id).execute()
        return {
            "message": "Profile picture updated successfully.",
            "avatar_url": public_url,
            "avatar_path": object_path,
            "profile": res.data[0] if res.data else {}
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to save avatar URL: {str(e)}")


@router.delete("/me/avatar")
async def delete_my_avatar(authorization: Optional[str] = Header(None)):
    """
    Removes the authenticated user's profile picture from Supabase Storage
    and resets avatar_url/avatar_path in public.profiles.
    """
    user, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)

    try:
        cur = user_client.table("profiles").select("avatar_path").eq("id", user.id).single().execute()
        old_path = cur.data.get("avatar_path") if cur.data else None

        if old_path:
            del_url = f"{settings.SUPABASE_URL}/storage/v1/object/avatars/{old_path}"
            async with httpx.AsyncClient(timeout=15.0) as client:
                await client.delete(del_url, headers={
                    "apikey": settings.SUPABASE_ANON_KEY,
                    "Authorization": f"Bearer {token}"
                })

        user_client.table("profiles").update({
            "avatar_url": None,
            "avatar_path": None,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }).eq("id", user.id).execute()

        return {"message": "Profile picture removed."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to remove avatar: {str(e)}")


@router.get("/me/activity")
async def get_my_activity(authorization: Optional[str] = Header(None)):
    """
    Returns the authenticated user's personal activity history from Supabase:
    - forum_posts: posts created by this user
    - forum_comments: comments & replies written by this user (with original post title)
    - events_created: events created by this user
    - events_registered: events this user has registered for (with cancellation eligibility)
    """
    user, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)

    try:
        # 1. My Forum Posts
        posts_res = user_client.table("forum_posts").select(
            "id, title, content, category, likes_count, created_at, forum_comments(count)"
        ).eq("user_id", user.id).order("created_at", desc=True).execute()

        my_posts = []
        for p in (posts_res.data or []):
            fc = p.get("forum_comments")
            rc = fc[0].get("count", 0) if (isinstance(fc, list) and fc and isinstance(fc[0], dict)) else 0
            my_posts.append({
                "id": p.get("id"),
                "title": p.get("title"),
                "content": p.get("content") or "",
                "category": p.get("category") or "general",
                "likes_count": p.get("likes_count") or 0,
                "comments_count": rc,
                "status": "published",
                "created_at": p.get("created_at")
            })

        # 2. My Comments & Replies
        comments_res = user_client.table("forum_comments").select(
            "id, post_id, parent_comment_id, content, created_at, forum_posts(id, title, category)"
        ).eq("user_id", user.id).order("created_at", desc=True).execute()

        my_comments = []
        for c in (comments_res.data or []):
            post_info = c.get("forum_posts") or {}
            my_comments.append({
                "id": c.get("id"),
                "post_id": c.get("post_id"),
                "parent_comment_id": c.get("parent_comment_id"),
                "is_reply": bool(c.get("parent_comment_id")),
                "content": c.get("content") or "",
                "post_title": post_info.get("title") or "Forum Discussion",
                "post_category": post_info.get("category") or "general",
                "created_at": c.get("created_at")
            })

        # 3. Events I Created
        ev_created_res = user_client.table("events").select("*").eq("created_by", user.id).order("created_at", desc=True).execute()
        my_events_created = []
        for ev in (ev_created_res.data or []):
            computed = compute_event_status(ev)
            item = dict(ev)
            item.update(computed)
            my_events_created.append(item)

        # 4. Events I Registered For
        ev_regs_res = user_client.table("event_registrations").select(
            "id, event_id, status, created_at, events(id, title, event_date, end_date, location, organizer, category, status, capacity, registered_count, registration_deadline)"
        ).eq("user_id", user.id).order("created_at", desc=True).execute()

        my_events_registered = []
        for r in (ev_regs_res.data or []):
            ev = r.get("events") or {}
            computed = compute_event_status(ev) if ev else {"has_started": True, "registration_status": "ended", "lifecycle_status": "past"}
            reg_status = r.get("status") or "registered"
            can_cancel = bool(reg_status == "registered" and not computed.get("has_started") and computed.get("registration_status") != "ended")
            my_events_registered.append({
                "registration_id": r.get("id"),
                "event_id": r.get("event_id"),
                "event_title": ev.get("title") or "Campus Event",
                "event_date": ev.get("event_date"),
                "end_date": ev.get("end_date"),
                "location": ev.get("location") or "TBD",
                "organizer": ev.get("organizer") or "",
                "event_status": computed.get("lifecycle_status", "upcoming"),
                "registration_status": reg_status,
                "registered_at": r.get("created_at"),
                "can_cancel": can_cancel
            })

        return {
            "forum_posts": my_posts,
            "forum_comments": my_comments,
            "events_created": my_events_created,
            "events_registered": my_events_registered
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to load activity: {str(e)}")


@router.get("/{user_id}")
async def get_public_profile(user_id: str):
    """
    Returns another student's public profile.
    Privacy enforced:
    - Never exposes email, role, or admin-only information.
    - Respects user's privacy_settings for optional fields.
    """
    supabase = get_supabase()
    try:
        res = supabase.table("profiles").select(
            "id, full_name, avatar_url, nationality, university, department, academic_year, bio, languages, social_links, privacy_settings, created_at"
        ).eq("id", user_id).single().execute()

        if not res.data:
            raise HTTPException(status_code=404, detail="Student profile not found.")

        p = res.data
        priv = p.get("privacy_settings") or {}
        public_profile = {
            "id": p.get("id"),
            "full_name": p.get("full_name") or "MingalarMate Student",
            "avatar_url": p.get("avatar_url"),
            "university": p.get("university") if priv.get("show_university", True) else None,
            "department": p.get("department") if priv.get("show_university", True) else None,
            "academic_year": p.get("academic_year") if priv.get("show_university", True) else None,
            "nationality": p.get("nationality") if priv.get("show_nationality", True) else None,
            "bio": p.get("bio") if priv.get("show_bio", True) else None,
            "languages": p.get("languages") or [],
            "social_links": p.get("social_links") if priv.get("show_social_links", True) else {},
            "created_at": p.get("created_at")
        }

        # Public forum posts by this user
        posts_res = supabase.table("forum_posts").select(
            "id, title, category, likes_count, created_at"
        ).eq("user_id", user_id).order("created_at", desc=True).limit(10).execute()

        # Public events created by this user
        events_res = supabase.table("events").select(
            "id, title, event_date, location, category, status"
        ).eq("created_by", user_id).order("event_date", desc=True).limit(10).execute()

        return {
            "profile": public_profile,
            "public_posts": posts_res.data or [],
            "public_events": events_res.data or []
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Profile not found: {str(e)}")
