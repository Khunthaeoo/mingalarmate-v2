from fastapi import APIRouter, HTTPException, Header, Query
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
import math
from app.services.supabase_client import get_supabase, get_supabase_for_user
from app.routers.events import compute_event_status, to_aware_taipei

router = APIRouter(prefix="/api/admin", tags=["Admin Dashboard"])

class RoleChangeRequest(BaseModel):
    user_id: str
    role: str  # 'student' or 'admin'

class ArticleCreateRequest(BaseModel):
    category_id: int
    title: str
    slug: str
    content: str
    summary: Optional[str] = ""
    language: Optional[str] = "en"
    is_published: Optional[bool] = True

class ArticleUpdateRequest(BaseModel):
    category_id: Optional[int] = None
    title: Optional[str] = None
    slug: Optional[str] = None
    content: Optional[str] = None
    summary: Optional[str] = None
    language: Optional[str] = None
    is_published: Optional[bool] = None

class ArticleStatusToggleRequest(BaseModel):
    is_published: bool

class AdminEventUpdateRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None
    organizer: Optional[str] = None
    category: Optional[str] = None
    capacity: Optional[int] = None
    event_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    registration_deadline: Optional[datetime] = None
    cover_image_url: Optional[str] = None
    status: Optional[str] = None  # 'active' or 'cancelled'

class AdminEventStatusRequest(BaseModel):
    status: str  # 'active' or 'cancelled'

class FeedbackStatusUpdateRequest(BaseModel):
    status: str  # 'new', 'reviewed', 'resolved'

async def verify_admin(authorization: Optional[str]):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required: No bearer token provided.")
    token = authorization.replace("Bearer ", "", 1).strip()
    if not token:
        raise HTTPException(status_code=401, detail="Authentication token is missing.")
    supabase = get_supabase()
    try:
        user_res = supabase.auth.get_user(token)
        if not user_res or not user_res.user:
            raise HTTPException(status_code=401, detail="Invalid or expired session token.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")

    profile_res = supabase.table("profiles").select("role, email").eq("id", user_res.user.id).single().execute()
    if not profile_res.data or profile_res.data.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="Forbidden: Administrator privilege required."
        )
    return user_res.user, token

# ==============================================================================
# 1. Metrics & Overview
# ==============================================================================
@router.get("/metrics")
async def get_dashboard_metrics(authorization: Optional[str] = Header(None)):
    """
    Returns platform statistics: students, articles, documents, vector chunks, chat queries, and average feedback.
    Strictly requires verified Administrator JWT (returns HTTP 401 if unauthenticated, HTTP 403 if non-admin).
    """
    _, token = await verify_admin(authorization)
    supabase = get_supabase_for_user(token)
    try:
        # User count
        users_res = supabase.table("profiles").select("id", count="exact").execute()
        student_count = users_res.count or len(users_res.data or [])

        # Articles count
        articles_res = supabase.table("articles").select("id", count="exact").execute()
        article_count = articles_res.count or len(articles_res.data or [])

        # Documents count
        docs_res = supabase.table("documents").select("id", count="exact").execute()
        doc_count = docs_res.count or len(docs_res.data or [])

        # Vector chunks count
        chunks_res = supabase.table("document_chunks").select("id", count="exact").execute()
        chunk_count = chunks_res.count or len(chunks_res.data or [])

        # Chat queries count
        chats_res = supabase.table("chat_messages").select("id", count="exact").eq("role", "user").execute()
        chat_count = chats_res.count or len(chats_res.data or [])

        # Feedback stats
        fb_res = supabase.table("feedback").select("rating").execute()
        feedbacks = fb_res.data or []
        avg_rating = round(sum(f["rating"] for f in feedbacks) / len(feedbacks), 1) if feedbacks else 5.0

        return {
            "students_registered": student_count,
            "articles_published": article_count,
            "documents_indexed": doc_count,
            "vector_chunks": chunk_count,
            "ai_queries_answered": chat_count,
            "total_feedbacks": len(feedbacks),
            "average_rating": avg_rating
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==============================================================================
# 2. Registered Students / User Management
# ==============================================================================
@router.get("/users")
async def list_registered_users(
    authorization: Optional[str] = Header(None),
    search: Optional[str] = Query(None, description="Search by full name or email"),
    role: Optional[str] = Query(None, description="Filter by role ('student' or 'admin')"),
    sort_by: str = Query("created_at", description="Field to sort by"),
    order: str = Query("desc", description="Sorting direction ('asc' or 'desc')"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Items per page")
):
    """
    List registered student and admin accounts with search, role filter, date sorting, and pagination.
    Only accessible by verified platform administrators.
    """
    _admin_user, token = await verify_admin(authorization)
    supabase = get_supabase_for_user(token)

    try:
        # Base query (selects * so both pre-006 and post-006 profile columns work seamlessly)
        query = supabase.table("profiles").select("*", count="exact")

        # Filter by role if provided
        if role and role.lower() in ["student", "admin"]:
            query = query.eq("role", role.lower())

        # Search by name, email, or university
        if search and search.strip():
            clean_search = search.strip()
            query = query.or_(f"email.ilike.%{clean_search}%,full_name.ilike.%{clean_search}%,university.ilike.%{clean_search}%")

        # Sorting
        desc = (order.lower() == "desc")
        valid_sort_fields = ["created_at", "email", "full_name", "role"]
        sort_field = sort_by if sort_by in valid_sort_fields else "created_at"
        query = query.order(sort_field, desc=desc)

        # Pagination range (0-indexed)
        start_idx = (page - 1) * limit
        end_idx = start_idx + limit - 1
        query = query.range(start_idx, end_idx)

        res = query.execute()
        users = res.data or []
        total_count = res.count or len(users)
        total_pages = math.ceil(total_count / limit) if total_count > 0 else 1

        # Format user objects with rich profile fields
        formatted_users = []
        for u in users:
            formatted_users.append({
                "id": u.get("id"),
                "email": u.get("email"),
                "full_name": u.get("full_name") or "Unnamed Student",
                "avatar_url": u.get("avatar_url"),
                "role": u.get("role") or "student",
                "registration_date": u.get("created_at"),
                "status": "Active",
                "preferred_language": u.get("preferred_language") or "en",
                "university": u.get("university") or "National Chi Nan University (NCNU)",
                "department": u.get("department") or "",
                "academic_year": u.get("academic_year") or "",
                "nationality": u.get("nationality") or "",
                "bio": u.get("bio") or "",
                "languages": u.get("languages") or []
            })

        return {
            "users": formatted_users,
            "total": total_count,
            "page": page,
            "limit": limit,
            "total_pages": total_pages
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to query users: {str(e)}")


@router.get("/users/{user_id}/activity")
async def get_admin_user_activity(
    user_id: str,
    authorization: Optional[str] = Header(None)
):
    """
    Returns a user's full profile (including admin-only email & role) and complete
    activity summary: forum posts, comments/replies, events created, and event registrations.
    Strictly Admin-only.
    """
    _admin_user, token = await verify_admin(authorization)
    admin_client = get_supabase_for_user(token)

    try:
        prof_res = admin_client.table("profiles").select("*").eq("id", user_id).single().execute()
        if not prof_res.data:
            raise HTTPException(status_code=404, detail="User profile not found.")
        profile = prof_res.data

        posts_res = admin_client.table("forum_posts").select(
            "id, title, category, likes_count, created_at, forum_comments(count)"
        ).eq("user_id", user_id).order("created_at", desc=True).execute()
        posts = []
        for p in (posts_res.data or []):
            fc = p.get("forum_comments")
            rc = fc[0].get("count", 0) if (isinstance(fc, list) and fc and isinstance(fc[0], dict)) else 0
            posts.append({
                "id": p.get("id"),
                "title": p.get("title"),
                "category": p.get("category"),
                "likes_count": p.get("likes_count") or 0,
                "comments_count": rc,
                "created_at": p.get("created_at")
            })

        comments_res = admin_client.table("forum_comments").select(
            "id, post_id, parent_comment_id, content, created_at, forum_posts(id, title)"
        ).eq("user_id", user_id).order("created_at", desc=True).execute()
        comments = []
        for c in (comments_res.data or []):
            pi = c.get("forum_posts") or {}
            comments.append({
                "id": c.get("id"),
                "post_id": c.get("post_id"),
                "is_reply": bool(c.get("parent_comment_id")),
                "content": c.get("content") or "",
                "post_title": pi.get("title") or "Forum Discussion",
                "created_at": c.get("created_at")
            })

        ev_created_res = admin_client.table("events").select("*").eq("created_by", user_id).order("created_at", desc=True).execute()
        events_created = []
        for ev in (ev_created_res.data or []):
            comp = compute_event_status(ev)
            item = dict(ev)
            item.update(comp)
            events_created.append(item)

        ev_regs_res = admin_client.table("event_registrations").select(
            "id, event_id, status, created_at, events(id, title, event_date, location, status)"
        ).eq("user_id", user_id).order("created_at", desc=True).execute()
        events_registered = []
        for r in (ev_regs_res.data or []):
            ev = r.get("events") or {}
            events_registered.append({
                "registration_id": r.get("id"),
                "event_id": r.get("event_id"),
                "event_title": ev.get("title") or "Event",
                "event_date": ev.get("event_date"),
                "location": ev.get("location") or "",
                "registration_status": r.get("status") or "registered",
                "registered_at": r.get("created_at")
            })

        return {
            "profile": profile,
            "forum_posts": posts,
            "forum_comments": comments,
            "events_created": events_created,
            "events_registered": events_registered
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to load user activity: {str(e)}")


@router.post("/set-role")
async def set_user_role(
    req: RoleChangeRequest, 
    authorization: Optional[str] = Header(None)
):
    """
    Updates user role (student / admin). Only accessible by verified administrators.
    """
    _admin_user, token = await verify_admin(authorization)
    if req.role not in ["student", "admin"]:
        raise HTTPException(status_code=400, detail="Invalid role. Must be 'student' or 'admin'.")

    supabase = get_supabase_for_user(token)
    try:
        res = supabase.table("profiles").update({"role": req.role}).eq("id", req.user_id).execute()
        return {"message": f"User role updated to {req.role}", "data": res.data}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# ==============================================================================
# 3. Published Articles / Article Management
# ==============================================================================
@router.get("/articles")
async def list_admin_articles(
    authorization: Optional[str] = Header(None),
    search: Optional[str] = Query(None, description="Search by title or summary"),
    category_id: Optional[int] = Query(None, description="Filter by category ID"),
    status: Optional[str] = Query(None, description="Filter by status ('published', 'draft', or 'all')"),
    sort_by: str = Query("created_at", description="Field to sort by"),
    order: str = Query("desc", description="Sorting direction ('asc' or 'desc')"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100)
):
    """
    Lists all articles (both published and draft) with category and author info.
    """
    _, token = await verify_admin(authorization)
    supabase = get_supabase_for_user(token)

    try:
        query = supabase.table("articles").select(
            "id, title, slug, summary, content, category_id, is_published, created_at, updated_at, last_reviewed, language, author_id, categories(id, name, name_zh, name_my), profiles:author_id(full_name, email)",
            count="exact"
        )

        if category_id:
            query = query.eq("category_id", category_id)

        if status == "published":
            query = query.eq("is_published", True)
        elif status == "draft":
            query = query.eq("is_published", False)

        if search and search.strip():
            clean_search = search.strip()
            query = query.or_(f"title.ilike.%{clean_search}%,summary.ilike.%{clean_search}%")

        desc = (order.lower() == "desc")
        valid_sort_fields = ["created_at", "title", "updated_at"]
        sort_field = sort_by if sort_by in valid_sort_fields else "created_at"
        query = query.order(sort_field, desc=desc)

        start_idx = (page - 1) * limit
        end_idx = start_idx + limit - 1
        query = query.range(start_idx, end_idx)

        res = query.execute()
        articles = res.data or []
        total_count = res.count or len(articles)
        total_pages = math.ceil(total_count / limit) if total_count > 0 else 1

        formatted_articles = []
        for a in articles:
            author_info = a.get("profiles") or {}
            category_info = a.get("categories") or {}
            formatted_articles.append({
                "id": a.get("id"),
                "title": a.get("title"),
                "slug": a.get("slug"),
                "summary": a.get("summary") or "",
                "content": a.get("content") or "",
                "category_id": a.get("category_id"),
                "category_name": category_info.get("name") or "General",
                "author_name": author_info.get("full_name") or author_info.get("email") or "MingalarMate Admin",
                "published_date": a.get("created_at"),
                "last_reviewed": a.get("last_reviewed"),
                "is_published": a.get("is_published", True),
                "status": "Published" if a.get("is_published", True) else "Draft",
                "language": a.get("language") or "en"
            })

        return {
            "articles": formatted_articles,
            "total": total_count,
            "page": page,
            "limit": limit,
            "total_pages": total_pages
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to query articles: {str(e)}")

@router.post("/articles")
async def create_article(
    req: ArticleCreateRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Creates a new Information Center article.
    """
    admin_user, token = await verify_admin(authorization)
    supabase = get_supabase_for_user(token)

    try:
        insert_data = {
            "category_id": req.category_id,
            "title": req.title.strip(),
            "slug": req.slug.strip().lower(),
            "content": req.content.strip(),
            "summary": req.summary.strip() if req.summary else req.content[:150].strip() + "...",
            "language": req.language or "en",
            "is_published": req.is_published,
            "author_id": admin_user.id
        }
        res = supabase.table("articles").insert(insert_data).execute()
        return {"message": "Article successfully created", "article": res.data[0] if res.data else {}}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to create article: {str(e)}")

@router.put("/articles/{article_id}")
async def update_article(
    article_id: str,
    req: ArticleUpdateRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Updates an existing article's title, content, summary, category, or status.
    """
    _, token = await verify_admin(authorization)
    supabase = get_supabase_for_user(token)

    update_fields = {}
    if req.title is not None: update_fields["title"] = req.title.strip()
    if req.slug is not None: update_fields["slug"] = req.slug.strip().lower()
    if req.content is not None: update_fields["content"] = req.content.strip()
    if req.summary is not None: update_fields["summary"] = req.summary.strip()
    if req.category_id is not None: update_fields["category_id"] = req.category_id
    if req.language is not None: update_fields["language"] = req.language
    if req.is_published is not None: update_fields["is_published"] = req.is_published

    if not update_fields:
        raise HTTPException(status_code=400, detail="No fields provided for update.")

    try:
        res = supabase.table("articles").update(update_fields).eq("id", article_id).execute()
        return {"message": "Article updated successfully", "article": res.data[0] if res.data else {}}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to update article: {str(e)}")

@router.patch("/articles/{article_id}/status")
async def toggle_article_status(
    article_id: str,
    req: ArticleStatusToggleRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Toggles an article's status between Published (true) and Draft (false).
    """
    _, token = await verify_admin(authorization)
    supabase = get_supabase_for_user(token)

    try:
        res = supabase.table("articles").update({"is_published": req.is_published}).eq("id", article_id).execute()
        status_label = "Published" if req.is_published else "Draft"
        return {"message": f"Article status updated to {status_label}", "article": res.data[0] if res.data else {}}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to toggle article status: {str(e)}")

@router.delete("/articles/{article_id}")
async def delete_article(
    article_id: str,
    authorization: Optional[str] = Header(None)
):
    """
    Deletes an article by ID.
    """
    _, token = await verify_admin(authorization)
    supabase = get_supabase_for_user(token)

    try:
        supabase.table("articles").delete().eq("id", article_id).execute()
        return {"message": "Article deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to delete article: {str(e)}")

# ==============================================================================
# 4. Complete Event Management (Admin Only — All Events & Creator Identity)
# ==============================================================================
@router.get("/events")
async def list_admin_events(
    authorization: Optional[str] = Header(None),
    search: Optional[str] = Query(None, description="Search by event title, organizer, creator name, or creator email"),
    status: Optional[str] = Query("all", description="Filter by DB status: all, active, cancelled"),
    timeframe: Optional[str] = Query("all", description="Filter by lifecycle: all, upcoming, ongoing, past, cancelled"),
    sort_by: str = Query("created_at", description="Sort field: created_at or event_date"),
    order: str = Query("desc", description="Sort order: desc or asc"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100)
):
    """
    Lists ALL events (upcoming, ongoing, past, cancelled) with creator profile
    identity (name + email) and summary counts. Strictly Admin-only.
    """
    _admin_user, token = await verify_admin(authorization)
    admin_client = get_supabase_for_user(token)

    try:
        res = admin_client.table("events").select(
            "*, profiles:created_by(id, full_name, email)"
        ).execute()
        raw_events = res.data or []

        enriched_all = []
        summary = {
            "total_events": 0,
            "upcoming_events": 0,
            "ongoing_events": 0,
            "past_events": 0,
            "cancelled_events": 0
        }

        for ev in raw_events:
            computed = compute_event_status(ev)
            lifecycle = computed["lifecycle_status"]
            summary["total_events"] += 1
            if lifecycle == "upcoming":
                summary["upcoming_events"] += 1
            elif lifecycle == "ongoing":
                summary["ongoing_events"] += 1
            elif lifecycle == "past":
                summary["past_events"] += 1
            elif lifecycle == "cancelled":
                summary["cancelled_events"] += 1

            creator = ev.get("profiles") or {}
            creator_name = creator.get("full_name") or ev.get("organizer") or "System / Seeded"
            creator_email = creator.get("email") or "—"

            enriched_all.append({
                "id": ev.get("id"),
                "title": ev.get("title"),
                "description": ev.get("description") or "",
                "location": ev.get("location") or "",
                "organizer": ev.get("organizer") or "",
                "category": ev.get("category") or "cultural",
                "cover_image_url": ev.get("cover_image_url"),
                "event_date": ev.get("event_date"),
                "end_date": ev.get("end_date"),
                "registration_deadline": ev.get("registration_deadline"),
                "capacity": ev.get("capacity"),
                "registered_count": ev.get("registered_count") or 0,
                "available_spaces": computed["available_spaces"],
                "created_at": ev.get("created_at"),
                "created_by": ev.get("created_by"),
                "creator_name": creator_name,
                "creator_email": creator_email,
                "status": computed["status"],
                "lifecycle_status": lifecycle,
                "registration_status": computed["registration_status"]
            })

        filtered = enriched_all
        if status and status.lower() in ("active", "cancelled"):
            filtered = [e for e in filtered if e["status"] == status.lower()]

        if timeframe and timeframe.lower() in ("upcoming", "ongoing", "past", "cancelled"):
            filtered = [e for e in filtered if e["lifecycle_status"] == timeframe.lower()]

        if search and search.strip():
            q = search.strip().lower()
            filtered = [
                e for e in filtered
                if q in (e["title"] or "").lower()
                or q in (e["organizer"] or "").lower()
                or q in (e["creator_name"] or "").lower()
                or q in (e["creator_email"] or "").lower()
            ]

        sort_key = "event_date" if sort_by == "event_date" else "created_at"
        reverse = (order.lower() != "asc")
        filtered.sort(key=lambda x: str(x.get(sort_key) or ""), reverse=reverse)

        total_matching = len(filtered)
        total_pages = math.ceil(total_matching / limit) if total_matching > 0 else 1
        start_idx = (page - 1) * limit
        page_slice = filtered[start_idx : start_idx + limit]

        return {
            "summary": summary,
            "events": page_slice,
            "total": total_matching,
            "page": page,
            "limit": limit,
            "total_pages": total_pages
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load admin events: {str(e)}")


@router.put("/events/{event_id}")
async def admin_update_event(
    event_id: str,
    req: AdminEventUpdateRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Allows an authorized administrator to edit any event's details.
    Preserves existing creator and registration records.
    """
    _admin_user, token = await verify_admin(authorization)
    admin_client = get_supabase_for_user(token)

    update_fields: Dict[str, Any] = {}
    if req.title is not None: update_fields["title"] = req.title.strip()
    if req.description is not None: update_fields["description"] = req.description.strip()
    if req.location is not None: update_fields["location"] = req.location.strip()
    if req.organizer is not None: update_fields["organizer"] = req.organizer.strip()
    if req.category is not None: update_fields["category"] = req.category
    if req.capacity is not None:
        if req.capacity < 1:
            raise HTTPException(status_code=400, detail="Capacity must be at least 1.")
        update_fields["capacity"] = req.capacity
    if req.cover_image_url is not None:
        update_fields["cover_image_url"] = req.cover_image_url.strip() or None
    if req.status is not None:
        if req.status not in ("active", "cancelled"):
            raise HTTPException(status_code=400, detail="Status must be 'active' or 'cancelled'.")
        update_fields["status"] = req.status

    start_dt = to_aware_taipei(req.event_date) if req.event_date else None
    end_dt = to_aware_taipei(req.end_date) if req.end_date else None
    deadline_dt = to_aware_taipei(req.registration_deadline) if req.registration_deadline else None

    if start_dt and end_dt and end_dt < start_dt:
        raise HTTPException(status_code=400, detail="End date/time cannot be earlier than start date/time.")
    if start_dt and deadline_dt and deadline_dt >= start_dt:
        raise HTTPException(status_code=400, detail="Registration deadline must be before event start.")

    if start_dt: update_fields["event_date"] = start_dt.isoformat()
    if end_dt: update_fields["end_date"] = end_dt.isoformat()
    if deadline_dt: update_fields["registration_deadline"] = deadline_dt.isoformat()

    if not update_fields:
        raise HTTPException(status_code=400, detail="No fields provided for update.")

    try:
        res = admin_client.table("events").update(update_fields).eq("id", event_id).execute()
        return {"message": "Event updated successfully.", "event": res.data[0] if res.data else {}}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to update event: {str(e)}")


@router.patch("/events/{event_id}/status")
async def admin_update_event_status(
    event_id: str,
    req: AdminEventStatusRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Allows an authorized administrator to cancel or restore an event
    without deleting registration history.
    """
    _admin_user, token = await verify_admin(authorization)
    if req.status not in ("active", "cancelled"):
        raise HTTPException(status_code=400, detail="Invalid status. Must be 'active' or 'cancelled'.")

    admin_client = get_supabase_for_user(token)
    try:
        res = admin_client.table("events").update({"status": req.status}).eq("id", event_id).execute()
        return {"message": f"Event status updated to {req.status}.", "event": res.data[0] if res.data else {}}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to update event status: {str(e)}")


@router.delete("/events/{event_id}")
async def admin_delete_event(
    event_id: str,
    authorization: Optional[str] = Header(None)
):
    """
    Permanently deletes an event. Strictly Admin-only.
    """
    _admin_user, token = await verify_admin(authorization)
    admin_client = get_supabase_for_user(token)
    try:
        admin_client.table("events").delete().eq("id", event_id).execute()
        return {"message": "Event deleted successfully."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to delete event: {str(e)}")


# ==============================================================================
# 5. Student & Website Feedback (Strictly Admin-Only Review)
# ==============================================================================
@router.get("/feedback")
async def get_recent_feedback(
    authorization: Optional[str] = Header(None),
    category: Optional[str] = Query(None),
    status: Optional[str] = Query(None)
):
    """
    Lists all student AI ratings and website feedback submissions.
    Strictly restricted to verified administrators.
    """
    _admin_user, token = await verify_admin(authorization)
    admin_client = get_supabase_for_user(token)
    try:
        query = admin_client.table("feedback").select(
            "id, user_id, name, email, category, message, comment, rating, status, created_at, profiles(email, full_name)"
        )
        if category and category != "all":
            query = query.eq("category", category)
        if status and status != "all":
            query = query.eq("status", status)
        res = query.order("created_at", desc=True).limit(100).execute()
        return res.data or []
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/feedback/{feedback_id}/status")
async def update_feedback_status(
    feedback_id: str,
    req: FeedbackStatusUpdateRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Updates a feedback item's status ('new', 'reviewed', 'resolved'). Admin-only.
    """
    _admin_user, token = await verify_admin(authorization)
    if req.status not in ("new", "reviewed", "resolved"):
        raise HTTPException(status_code=400, detail="Status must be 'new', 'reviewed', or 'resolved'.")

    admin_client = get_supabase_for_user(token)
    try:
        res = admin_client.table("feedback").update({"status": req.status}).eq("id", feedback_id).execute()
        return {"message": f"Feedback marked as {req.status}.", "feedback": res.data[0] if res.data else {}}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))



# ==============================================================================
# 6. Student Experience Management (Admin Moderation — Phase 1)
# ==============================================================================
class AdminExperienceRejectRequest(BaseModel):
    rejection_reason: str


class AdminExperienceEditRequest(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None
    content: Optional[str] = None
    category: Optional[str] = None
    language: Optional[str] = None
    is_featured: Optional[bool] = None


@router.get("/experiences")
async def list_admin_experiences(
    authorization: Optional[str] = Header(None),
    status: Optional[str] = Query("all"),
    category: Optional[str] = Query("all"),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    """Lists all student experience submissions (including drafts, pending, revisions, published, rejected, archived)."""
    _admin_user, token = await verify_admin(authorization)
    admin_client = get_supabase_for_user(token)

    try:
        query = admin_client.table("experiences").select(
            "id, author_id, parent_experience_id, title, summary, content, category, language, "
            "cover_image_url, additional_images, status, is_featured, author_confirmed, "
            "rejection_reason, reviewer_id, likes_count, comments_count, published_at, created_at, updated_at, "
            "profiles:author_id(full_name, email, university)",
            count="exact",
        )
        if status and status != "all":
            query = query.eq("status", status)
        if category and category != "all":
            query = query.eq("category", category)
        if search and search.strip():
            term = search.strip().replace(",", " ")[:100]
            query = query.or_(f"title.ilike.%{term}%,summary.ilike.%{term}%")

        start_idx = (page - 1) * limit
        end_idx = start_idx + limit - 1
        res = query.order("updated_at", desc=True).range(start_idx, end_idx).execute()

        rows = res.data or []
        total = res.count if res.count is not None else len(rows)
        total_pages = math.ceil(total / limit) if total > 0 else 1

        formatted = []
        for r in rows:
            author = r.get("profiles") or {}
            formatted.append({
                "id": r.get("id"),
                "author_id": r.get("author_id"),
                "parent_experience_id": r.get("parent_experience_id"),
                "is_revision": bool(r.get("parent_experience_id")),
                "author_name": author.get("full_name") or author.get("email") or "Student",
                "author_email": author.get("email") or "",
                "author_university": author.get("university") or "",
                "title": r.get("title") or "",
                "summary": r.get("summary") or "",
                "content": r.get("content") or "",
                "category": r.get("category") or "Other",
                "language": r.get("language") or "en",
                "cover_image_url": r.get("cover_image_url"),
                "additional_images": r.get("additional_images") or [],
                "status": r.get("status") or "draft",
                "is_featured": bool(r.get("is_featured")),
                "rejection_reason": r.get("rejection_reason"),
                "likes_count": r.get("likes_count") or 0,
                "comments_count": r.get("comments_count") or 0,
                "published_at": r.get("published_at"),
                "created_at": r.get("created_at"),
                "updated_at": r.get("updated_at"),
            })

        return {
            "experiences": formatted,
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": total_pages,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to load student experiences: {str(e)}")


@router.post("/experiences/{experience_id}/approve")
async def approve_admin_experience(
    experience_id: str,
    authorization: Optional[str] = Header(None),
):
    """
    Approves a pending student experience:
    - If it is a revision of a published story, invokes PostgreSQL RPC approve_experience_revision()
      atomically so the original published story ID, URL, likes, and comments are preserved.
    - Otherwise sets status='published', records reviewer_id and published_at.
    """
    admin_user, token = await verify_admin(authorization)
    admin_client = get_supabase_for_user(token)

    cur_res = admin_client.table("experiences").select("id, status, parent_experience_id").eq("id", experience_id).execute()
    if not cur_res.data:
        raise HTTPException(status_code=404, detail="Submission not found.")
    cur = cur_res.data[0]

    if cur.get("parent_experience_id"):
        try:
            rpc_res = admin_client.rpc("approve_experience_revision", {"target_revision_id": experience_id}).execute()
            return {
                "message": "Story revision approved and applied to the live published story.",
                "published_experience_id": rpc_res.data,
            }
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to approve revision: {str(e)}")

    try:
        from datetime import timezone
        now_iso = datetime.now(timezone.utc).isoformat()
        res = (
            admin_client.table("experiences")
            .update({
                "status": "published",
                "reviewer_id": admin_user.id,
                "published_at": now_iso,
                "rejection_reason": None,
            })
            .eq("id", experience_id)
            .execute()
        )
        return {
            "message": "Student experience approved and published.",
            "experience": res.data[0] if res.data else {},
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to approve story: {str(e)}")


@router.post("/experiences/{experience_id}/reject")
async def reject_admin_experience(
    experience_id: str,
    req: AdminExperienceRejectRequest,
    authorization: Optional[str] = Header(None),
):
    """Rejects a student experience submission with a required explanation for the author."""
    admin_user, token = await verify_admin(authorization)
    reason = (req.rejection_reason or "").strip()
    if len(reason) < 3:
        raise HTTPException(status_code=400, detail="A rejection explanation (at least 3 characters) is required.")

    admin_client = get_supabase_for_user(token)
    try:
        res = (
            admin_client.table("experiences")
            .update({
                "status": "rejected",
                "rejection_reason": reason[:1000],
                "reviewer_id": admin_user.id,
            })
            .eq("id", experience_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=404, detail="Submission not found.")
        return {"message": "Submission rejected with feedback.", "experience": res.data[0]}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to reject story: {str(e)}")


@router.post("/experiences/{experience_id}/archive")
async def archive_admin_experience(
    experience_id: str,
    authorization: Optional[str] = Header(None),
):
    """Archives a published student experience so it is removed from public listings safely."""
    admin_user, token = await verify_admin(authorization)
    admin_client = get_supabase_for_user(token)
    try:
        res = (
            admin_client.table("experiences")
            .update({
                "status": "archived",
                "is_featured": False,
                "reviewer_id": admin_user.id,
            })
            .eq("id", experience_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=404, detail="Story not found.")
        return {"message": "Story archived successfully.", "experience": res.data[0]}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to archive story: {str(e)}")


@router.put("/experiences/{experience_id}")
async def admin_edit_experience(
    experience_id: str,
    req: AdminExperienceEditRequest,
    authorization: Optional[str] = Header(None),
):
    """Allows verified administrators to edit content or toggle featured status (records reviewer_id)."""
    admin_user, token = await verify_admin(authorization)
    update_fields: Dict[str, Any] = {"reviewer_id": admin_user.id}

    if req.title is not None: update_fields["title"] = req.title.strip()[:150]
    if req.summary is not None: update_fields["summary"] = req.summary.strip()[:300]
    if req.content is not None: update_fields["content"] = req.content.strip()[:20000]
    if req.category is not None: update_fields["category"] = req.category.strip()
    if req.language is not None: update_fields["language"] = req.language.strip()
    if req.is_featured is not None: update_fields["is_featured"] = bool(req.is_featured)

    if len(update_fields) == 1:
        raise HTTPException(status_code=400, detail="No fields provided for update.")

    admin_client = get_supabase_for_user(token)
    try:
        res = admin_client.table("experiences").update(update_fields).eq("id", experience_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail="Story not found.")
        return {"message": "Story updated by administrator.", "experience": res.data[0]}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to update story: {str(e)}")
