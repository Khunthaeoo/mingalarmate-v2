from fastapi import APIRouter, HTTPException, Header, Query, UploadFile, File, Request
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timezone
import math
import uuid
import httpx

from app.config import settings
from app.services.supabase_client import get_supabase, get_supabase_for_user
from app.services.rate_limiter import experience_submit_limiter, experience_upload_limiter
from app.routers.profiles import verify_authenticated_user

router = APIRouter(prefix="/api/experiences", tags=["Student Experiences"])

ALLOWED_CATEGORIES = [
    "University Life",
    "Scholarships",
    "University Applications",
    "Part-time Jobs",
    "Accommodation",
    "Learning Chinese",
    "Taiwan Culture",
    "Daily Life",
    "Student Activities",
    "Personal Journey",
    "Other",
]
ALLOWED_CATEGORIES_SET = set(ALLOWED_CATEGORIES)
ALLOWED_LANGUAGES = {"en", "my", "zh-TW"}
ALLOWED_IMAGE_TYPES = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_ADDITIONAL_IMAGES = 5


class ExperienceCreateRequest(BaseModel):
    title: str
    summary: str
    content: str
    category: str
    language: str = "en"
    cover_image_url: Optional[str] = None
    cover_image_path: Optional[str] = None
    additional_images: Optional[List[str]] = None
    status: str = "draft"  # 'draft' or 'pending_review'
    author_confirmed: bool = False


class ExperienceUpdateRequest(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None
    content: Optional[str] = None
    category: Optional[str] = None
    language: Optional[str] = None
    cover_image_url: Optional[str] = None
    cover_image_path: Optional[str] = None
    additional_images: Optional[List[str]] = None
    status: Optional[str] = None  # 'draft' or 'pending_review'
    author_confirmed: Optional[bool] = None


class ExperienceSubmitRequest(BaseModel):
    author_confirmed: bool = True


def _validate_image_magic_bytes(data: bytes, content_type: str) -> bool:
    """Validates actual file header magic bytes, not just filename or MIME header."""
    if content_type in ("image/jpeg", "image/jpg"):
        return len(data) >= 3 and data[:3] == b"\xff\xd8\xff"
    if content_type == "image/png":
        return len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n"
    if content_type == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def _sanitize_http_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    clean = url.strip()
    if not clean:
        return None
    if not (clean.startswith("https://") or clean.startswith("http://")):
        raise HTTPException(status_code=400, detail="Image URLs must start with https:// or http://.")
    return clean[:1000]


def _validate_story_fields(
    title: str,
    summary: str,
    content: str,
    category: str,
    language: str,
    status: str,
    author_confirmed: bool,
):
    clean_title = (title or "").strip()
    clean_summary = (summary or "").strip()
    clean_content = (content or "").strip()
    clean_category = (category or "").strip()
    clean_language = (language or "en").strip()
    clean_status = (status or "draft").strip()

    if not (1 <= len(clean_title) <= 150):
        raise HTTPException(status_code=400, detail="Title is required (1 to 150 characters).")
    if not (1 <= len(clean_summary) <= 300):
        raise HTTPException(status_code=400, detail="Short summary is required (1 to 300 characters).")
    if not (1 <= len(clean_content) <= 20000):
        raise HTTPException(status_code=400, detail="Story content is required (1 to 20,000 characters).")
    if clean_category not in ALLOWED_CATEGORIES_SET:
        raise HTTPException(status_code=400, detail="Invalid story category selected.")
    if clean_language not in ALLOWED_LANGUAGES:
        raise HTTPException(status_code=400, detail="Language must be 'en', 'my', or 'zh-TW'.")
    if clean_status not in ("draft", "pending_review"):
        raise HTTPException(status_code=400, detail="Status must be 'draft' or 'pending_review'.")
    if clean_status == "pending_review" and not author_confirmed:
        raise HTTPException(
            status_code=400,
            detail="You must confirm that this is your own experience before submitting for review."
        )

    return clean_title, clean_summary, clean_content, clean_category, clean_language, clean_status


def _format_experience_row(row: dict, include_content: bool = True) -> dict:
    author = row.get("profiles") or {}
    out = {
        "id": row.get("id"),
        "author_id": row.get("author_id"),
        "parent_experience_id": row.get("parent_experience_id"),
        "author_name": author.get("full_name") or "MingalarMate Student",
        "author_avatar_url": author.get("avatar_url"),
        "author_university": author.get("university") or "",
        "title": row.get("title") or "",
        "summary": row.get("summary") or "",
        "category": row.get("category") or "Other",
        "language": row.get("language") or "en",
        "cover_image_url": row.get("cover_image_url"),
        "cover_image_path": row.get("cover_image_path"),
        "additional_images": row.get("additional_images") or [],
        "status": row.get("status") or "draft",
        "is_featured": bool(row.get("is_featured")),
        "author_confirmed": bool(row.get("author_confirmed")),
        "rejection_reason": row.get("rejection_reason"),
        "likes_count": row.get("likes_count") or 0,
        "comments_count": row.get("comments_count") or 0,
        "published_at": row.get("published_at"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }
    if include_content:
        out["content"] = row.get("content") or ""
    return out


# ==============================================================================
# 1. PUBLIC ENDPOINTS
# ==============================================================================

@router.get("/categories")
async def list_experience_categories():
    """Returns supported Student Experience categories and content languages."""
    return {
        "categories": ALLOWED_CATEGORIES,
        "languages": [
            {"code": "en", "label": "English"},
            {"code": "my", "label": "မြန်မာ (Burmese)"},
            {"code": "zh-TW", "label": "繁體中文 (Traditional Chinese)"},
        ],
    }


@router.get("")
async def list_published_experiences(
    category: Optional[str] = Query(None),
    language: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    sort: str = Query("latest", description="latest | oldest | popular | commented"),
    featured: Optional[bool] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(9, ge=1, le=50),
):
    """
    Lists published top-level student experiences with server-side filtering,
    sorting, and pagination. Never returns drafts, pending, rejected, or revisions.
    """
    supabase = get_supabase()
    try:
        query = (
            supabase.table("experiences")
            .select(
                "id, author_id, parent_experience_id, title, summary, category, language, "
                "cover_image_url, status, is_featured, likes_count, comments_count, "
                "published_at, created_at, updated_at, "
                "profiles:author_id(full_name, avatar_url, university)",
                count="exact",
            )
            .eq("status", "published")
            .is_("parent_experience_id", "null")
        )

        if category and category != "all":
            query = query.eq("category", category)
        if language and language != "all":
            query = query.eq("language", language)
        if featured is True:
            query = query.eq("is_featured", True)
        if q and q.strip():
            term = q.strip().replace(",", " ")[:100]
            query = query.or_(f"title.ilike.%{term}%,summary.ilike.%{term}%,content.ilike.%{term}%")

        if sort == "oldest":
            query = query.order("published_at", desc=False).order("created_at", desc=False)
        elif sort == "popular":
            query = query.order("likes_count", desc=True).order("published_at", desc=True)
        elif sort == "commented":
            query = query.order("comments_count", desc=True).order("published_at", desc=True)
        else:
            query = query.order("published_at", desc=True).order("created_at", desc=True)

        start_idx = (page - 1) * limit
        end_idx = start_idx + limit - 1
        res = query.range(start_idx, end_idx).execute()

        rows = res.data or []
        total = res.count if res.count is not None else len(rows)
        total_pages = math.ceil(total / limit) if total > 0 else 1

        return {
            "experiences": [_format_experience_row(r, include_content=False) for r in rows],
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": total_pages,
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to load student experiences: {str(e)}")


# ==============================================================================
# 2. AUTHENTICATED STUDENT ENDPOINTS (Must be declared BEFORE /{experience_id})
# ==============================================================================

@router.get("/my")
async def list_my_experiences(
    authorization: Optional[str] = Header(None),
    status: Optional[str] = Query("all"),
):
    """Returns all stories and pending revisions created by the authenticated user."""
    user, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)

    try:
        query = (
            user_client.table("experiences")
            .select(
                "id, author_id, parent_experience_id, title, summary, content, category, language, "
                "cover_image_url, cover_image_path, additional_images, status, is_featured, "
                "author_confirmed, rejection_reason, likes_count, comments_count, "
                "published_at, created_at, updated_at, "
                "profiles:author_id(full_name, avatar_url, university)"
            )
            .eq("author_id", user.id)
        )
        if status and status != "all":
            if status not in ("draft", "pending_review", "published", "rejected", "archived"):
                raise HTTPException(status_code=400, detail="Invalid status filter.")
            query = query.eq("status", status)

        res = query.order("updated_at", desc=True).execute()
        rows = res.data or []
        return {
            "experiences": [_format_experience_row(r, include_content=True) for r in rows],
            "total": len(rows),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to load your experiences: {str(e)}")


@router.post("/images/upload")
async def upload_experience_image(
    request: Request,
    file: UploadFile = File(...),
    authorization: Optional[str] = Header(None),
):
    """
    Uploads a story cover or gallery image to Supabase Storage bucket 'experience-images'.
    Validates MIME type, magic bytes (JPEG/PNG/WebP), and 5 MB max size.
    Uses caller's Bearer JWT so Storage RLS enforces folder ownership (<user_id>/...).
    """
    experience_upload_limiter.check(
        request,
        detail="Too many image uploads. Please wait a minute and try again."
    )
    user, token = verify_authenticated_user(authorization)

    content_type = (file.content_type or "").lower().strip()
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Invalid image format. Only JPEG, PNG, and WebP images are allowed."
        )

    img_bytes = await file.read()
    if len(img_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(img_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="Image is too large. Maximum allowed size is 5 MB.")

    if not _validate_image_magic_bytes(img_bytes, content_type):
        raise HTTPException(
            status_code=400,
            detail="File content does not match a valid JPEG, PNG, or WebP image."
        )

    ext = ALLOWED_IMAGE_TYPES[content_type]
    object_path = f"{user.id}/{uuid.uuid4().hex}.{ext}"
    upload_url = f"{settings.SUPABASE_URL}/storage/v1/object/experience-images/{object_path}"
    storage_headers = {
        "apikey": settings.SUPABASE_ANON_KEY,
        "Authorization": f"Bearer {token}",
        "Content-Type": content_type,
        "x-upsert": "false",
    }

    async with httpx.AsyncClient(timeout=25.0) as client:
        up_res = await client.post(upload_url, headers=storage_headers, content=img_bytes)
        if up_res.status_code not in (200, 201):
            raise HTTPException(
                status_code=400,
                detail=f"Image upload failed ({up_res.status_code}). Please try again."
            )

    public_url = f"{settings.SUPABASE_URL}/storage/v1/object/public/experience-images/{object_path}"
    return {
        "image_url": public_url,
        "image_path": object_path,
        "content_type": content_type,
        "size": len(img_bytes),
    }


@router.post("")
async def create_experience(
    req: ExperienceCreateRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    """Creates a new Student Experience as Draft or Pending Review."""
    experience_submit_limiter.check(
        request,
        detail="Too many story submissions. Please wait a minute and try again."
    )
    user, token = verify_authenticated_user(authorization)

    title, summary, content, category, language, status = _validate_story_fields(
        req.title, req.summary, req.content, req.category, req.language, req.status, req.author_confirmed
    )

    cover_url = _sanitize_http_url(req.cover_image_url)
    cover_path = (req.cover_image_path or "").strip()[:300] or None
    if cover_path and not cover_path.startswith(f"{user.id}/"):
        raise HTTPException(status_code=403, detail="Invalid cover image path ownership.")

    clean_extra_imgs = []
    for img_url in (req.additional_images or [])[:MAX_ADDITIONAL_IMAGES]:
        safe_u = _sanitize_http_url(img_url)
        if safe_u:
            clean_extra_imgs.append(safe_u)

    user_client = get_supabase_for_user(token)
    payload = {
        "author_id": user.id,
        "title": title,
        "summary": summary,
        "content": content,
        "category": category,
        "language": language,
        "cover_image_url": cover_url,
        "cover_image_path": cover_path,
        "additional_images": clean_extra_imgs,
        "status": status,
        "author_confirmed": bool(req.author_confirmed),
    }

    try:
        res = user_client.table("experiences").insert(payload).execute()
        created = res.data[0] if res.data else {}
        return {
            "message": "Story submitted for administrator review." if status == "pending_review" else "Draft saved successfully.",
            "experience": _format_experience_row(created, include_content=True),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to save story: {str(e)}")


@router.get("/{experience_id}")
async def get_experience_detail(
    experience_id: str,
    authorization: Optional[str] = Header(None),
):
    """
    Returns full story detail.
    - Published top-level stories are viewable by everyone.
    - Non-published stories (draft/pending/rejected) are viewable only by their author or an admin.
    """
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "", 1).strip()
        client = get_supabase_for_user(token) if token else get_supabase()
    else:
        client = get_supabase()

    try:
        res = (
            client.table("experiences")
            .select(
                "id, author_id, parent_experience_id, title, summary, content, category, language, "
                "cover_image_url, cover_image_path, additional_images, status, is_featured, "
                "author_confirmed, rejection_reason, likes_count, comments_count, "
                "published_at, created_at, updated_at, "
                "profiles:author_id(full_name, avatar_url, university)"
            )
            .eq("id", experience_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=404, detail="Student experience not found.")

        story = _format_experience_row(res.data[0], include_content=True)

        # Related published stories (same category first, excluding current story)
        related = []
        if story["status"] == "published" and not story["parent_experience_id"]:
            try:
                rel_res = (
                    get_supabase()
                    .table("experiences")
                    .select(
                        "id, author_id, title, summary, category, language, cover_image_url, "
                        "status, likes_count, comments_count, published_at, "
                        "profiles:author_id(full_name, avatar_url, university)"
                    )
                    .eq("status", "published")
                    .is_("parent_experience_id", "null")
                    .eq("category", story["category"])
                    .neq("id", story["id"])
                    .order("published_at", desc=True)
                    .limit(3)
                    .execute()
                )
                related = [_format_experience_row(r, include_content=False) for r in (rel_res.data or [])]
            except Exception:
                related = []

        return {"experience": story, "related": related}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail="Student experience not found.")


@router.put("/{experience_id}")
async def update_experience(
    experience_id: str,
    req: ExperienceUpdateRequest,
    authorization: Optional[str] = Header(None),
):
    """
    Updates an author's own story:
    - Draft or Rejected story -> updated in place (can save as 'draft' or submit as 'pending_review').
    - Published top-level story -> creates a linked 'pending_review' revision row so the live
      published story remains untouched until an admin approves the revision.
    """
    user, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)

    try:
        cur_res = user_client.table("experiences").select("*").eq("id", experience_id).execute()
        if not cur_res.data:
            raise HTTPException(status_code=404, detail="Story not found.")
        cur = cur_res.data[0]
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="Story not found.")

    if cur.get("author_id") != user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own stories.")

    cur_status = cur.get("status")
    next_title = req.title if req.title is not None else cur.get("title", "")
    next_summary = req.summary if req.summary is not None else cur.get("summary", "")
    next_content = req.content if req.content is not None else cur.get("content", "")
    next_category = req.category if req.category is not None else cur.get("category", "Other")
    next_language = req.language if req.language is not None else cur.get("language", "en")
    next_confirmed = req.author_confirmed if req.author_confirmed is not None else bool(cur.get("author_confirmed"))

    # Case 1: Editing an already-published story -> create safe pending_review revision
    if cur_status == "published" and cur.get("parent_experience_id") is None:
        title, summary, content, category, language, _ = _validate_story_fields(
            next_title, next_summary, next_content, next_category, next_language, "pending_review", next_confirmed
        )
        cover_url = _sanitize_http_url(req.cover_image_url) if req.cover_image_url is not None else cur.get("cover_image_url")
        cover_path = req.cover_image_path if req.cover_image_path is not None else cur.get("cover_image_path")
        if cover_path and not cover_path.startswith(f"{user.id}/"):
            raise HTTPException(status_code=403, detail="Invalid cover image path ownership.")

        extra_imgs = cur.get("additional_images") or []
        if req.additional_images is not None:
            extra_imgs = [u for u in (_sanitize_http_url(x) for x in req.additional_images[:MAX_ADDITIONAL_IMAGES]) if u]

        rev_payload = {
            "author_id": user.id,
            "parent_experience_id": cur["id"],
            "title": title,
            "summary": summary,
            "content": content,
            "category": category,
            "language": language,
            "cover_image_url": cover_url,
            "cover_image_path": cover_path,
            "additional_images": extra_imgs,
            "status": "pending_review",
            "author_confirmed": True,
        }
        try:
            rev_res = user_client.table("experiences").insert(rev_payload).execute()
            created_rev = rev_res.data[0] if rev_res.data else {}
            return {
                "message": "Revision submitted for administrator review. Your original published story remains live until approved.",
                "is_revision": True,
                "experience": _format_experience_row(created_rev, include_content=True),
            }
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to submit revision: {str(e)}")

    # Case 2: Editing a draft or rejected story in place
    if cur_status not in ("draft", "rejected"):
        raise HTTPException(
            status_code=400,
            detail="Stories currently pending review or archived cannot be edited."
        )

    target_status = req.status if req.status is not None else "draft"
    title, summary, content, category, language, status = _validate_story_fields(
        next_title, next_summary, next_content, next_category, next_language, target_status, next_confirmed
    )

    update_data = {
        "title": title,
        "summary": summary,
        "content": content,
        "category": category,
        "language": language,
        "status": status,
        "author_confirmed": bool(next_confirmed),
    }
    if req.cover_image_url is not None:
        update_data["cover_image_url"] = _sanitize_http_url(req.cover_image_url)
    if req.cover_image_path is not None:
        cp = (req.cover_image_path or "").strip()[:300] or None
        if cp and not cp.startswith(f"{user.id}/"):
            raise HTTPException(status_code=403, detail="Invalid cover image path ownership.")
        update_data["cover_image_path"] = cp
    if req.additional_images is not None:
        update_data["additional_images"] = [
            u for u in (_sanitize_http_url(x) for x in req.additional_images[:MAX_ADDITIONAL_IMAGES]) if u
        ]

    try:
        res = user_client.table("experiences").update(update_data).eq("id", experience_id).execute()
        updated = res.data[0] if res.data else {}
        return {
            "message": "Story submitted for administrator review." if status == "pending_review" else "Draft updated successfully.",
            "is_revision": False,
            "experience": _format_experience_row(updated, include_content=True),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to update story: {str(e)}")


@router.post("/{experience_id}/submit")
async def submit_experience_for_review(
    experience_id: str,
    req: ExperienceSubmitRequest,
    authorization: Optional[str] = Header(None),
):
    """Transitions an author's own draft or rejected story into pending_review."""
    user, token = verify_authenticated_user(authorization)
    if not req.author_confirmed:
        raise HTTPException(
            status_code=400,
            detail="You must confirm that this is your own experience before submitting for review."
        )

    user_client = get_supabase_for_user(token)
    cur_res = user_client.table("experiences").select("id, author_id, status").eq("id", experience_id).execute()
    if not cur_res.data:
        raise HTTPException(status_code=404, detail="Story not found.")
    cur = cur_res.data[0]
    if cur["author_id"] != user.id:
        raise HTTPException(status_code=403, detail="You can only submit your own stories.")
    if cur["status"] not in ("draft", "rejected"):
        raise HTTPException(status_code=400, detail="Only draft or rejected stories can be submitted for review.")

    try:
        res = (
            user_client.table("experiences")
            .update({"status": "pending_review", "author_confirmed": True})
            .eq("id", experience_id)
            .execute()
        )
        return {
            "message": "Story submitted for administrator review.",
            "experience": _format_experience_row(res.data[0], include_content=True) if res.data else {},
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to submit story: {str(e)}")


@router.delete("/{experience_id}")
async def delete_draft_experience(
    experience_id: str,
    authorization: Optional[str] = Header(None),
):
    """Allows an author to delete their own Draft story (published stories require admin archive)."""
    user, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)

    cur_res = user_client.table("experiences").select("id, author_id, status, cover_image_path").eq("id", experience_id).execute()
    if not cur_res.data:
        raise HTTPException(status_code=404, detail="Story not found.")
    cur = cur_res.data[0]

    if cur["author_id"] != user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own drafts.")
    if cur["status"] != "draft":
        raise HTTPException(
            status_code=400,
            detail="Only draft stories can be deleted directly. Published stories must be archived by an administrator."
        )

    try:
        user_client.table("experiences").delete().eq("id", experience_id).execute()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to delete draft: {str(e)}")

    # Best-effort cleanup of uploaded cover image from Storage
    cover_path = cur.get("cover_image_path")
    if cover_path and cover_path.startswith(f"{user.id}/"):
        try:
            del_url = f"{settings.SUPABASE_URL}/storage/v1/object/experience-images/{cover_path}"
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.delete(del_url, headers={
                    "apikey": settings.SUPABASE_ANON_KEY,
                    "Authorization": f"Bearer {token}",
                })
        except Exception:
            pass

    return {"message": "Draft deleted successfully."}
