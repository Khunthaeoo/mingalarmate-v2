from fastapi import APIRouter, HTTPException, Query, Header
from pydantic import BaseModel
from typing import Optional, Set
from app.services.supabase_client import get_supabase, get_supabase_for_user

router = APIRouter(prefix="/api/forum", tags=["Community Forum"])


class PostCreateRequest(BaseModel):
    title: str
    content: str
    category: Optional[str] = "general"
    author_name: Optional[str] = None
    language: Optional[str] = "en"


class CommentCreateRequest(BaseModel):
    content: str
    author_name: Optional[str] = None
    parent_comment_id: Optional[str] = None


class PostUpdateRequest(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    category: Optional[str] = None


class CommentUpdateRequest(BaseModel):
    content: str


def verify_authenticated_user(authorization: Optional[str]):
    """
    Verifies a Supabase Bearer JWT token and returns (user, display_name, token).
    Raises HTTP 401 if missing, malformed, or invalid/expired.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Please sign in to continue. You need an account to participate in discussions."
        )
    token = authorization.replace("Bearer ", "", 1).strip()
    if not token:
        raise HTTPException(
            status_code=401,
            detail="Authentication token is missing. Please sign in."
        )

    supabase = get_supabase()
    try:
        user_res = supabase.auth.get_user(token)
        if not user_res or not user_res.user:
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired session. Please sign in again."
            )
        user = user_res.user
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token. Please sign in again."
        )

    display_name = None
    try:
        prof_res = supabase.table("profiles").select("full_name").eq("id", user.id).single().execute()
        if prof_res.data and prof_res.data.get("full_name"):
            display_name = prof_res.data["full_name"]
    except Exception:
        pass

    if not display_name:
        meta = getattr(user, "user_metadata", None) or {}
        display_name = meta.get("full_name") or (user.email.split("@")[0] if user.email else "Student")

    return user, display_name, token


def try_get_optional_user_id(authorization: Optional[str]) -> Optional[str]:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.replace("Bearer ", "", 1).strip()
    if not token:
        return None
    try:
        user_res = get_supabase().auth.get_user(token)
        if user_res and user_res.user:
            return user_res.user.id
    except Exception:
        pass
    return None


def get_user_liked_post_ids(user_id: Optional[str]) -> Set[str]:
    if not user_id:
        return set()
    try:
        res = get_supabase().table("forum_post_likes").select("post_id").eq("user_id", user_id).execute()
        return {row["post_id"] for row in (res.data or [])}
    except Exception:
        return set()


def format_post_row(p: dict, liked_ids: Set[str]) -> dict:
    fc = p.get("forum_comments")
    replies_count = 0
    if isinstance(fc, list) and len(fc) > 0 and isinstance(fc[0], dict):
        replies_count = fc[0].get("count", 0)
    elif isinstance(fc, int):
        replies_count = fc

    return {
        "id": p.get("id"),
        "user_id": p.get("user_id"),
        "author_name": p.get("author_name") or "Student",
        "category": p.get("category") or "general",
        "title": p.get("title"),
        "content": p.get("content"),
        "language": p.get("language") or "en",
        "likes_count": p.get("likes_count") or 0,
        "replies_count": replies_count,
        "liked_by_me": p.get("id") in liked_ids,
        "created_at": p.get("created_at")
    }


@router.get("/posts")
async def list_posts(
    category: Optional[str] = Query(None),
    language: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    sort: str = Query("latest", description="Sort order: 'latest' or 'popular'"),
    authorization: Optional[str] = Header(None)
):
    """
    Lists community forum posts with category filtering, keyword search, and sorting.
    Publicly accessible to guests and authenticated users.
    - sort='latest': newest posts first
    - sort='popular': highest likes_count first, tie-broken by newest created_at first
    """
    user_id = try_get_optional_user_id(authorization)
    liked_ids = get_user_liked_post_ids(user_id)
    supabase = get_supabase()
    try:
        query = supabase.table("forum_posts").select(
            "id, user_id, author_name, category, title, content, language, likes_count, created_at, forum_comments(count)"
        )

        if category and category != "all":
            query = query.eq("category", category)

        if language:
            query = query.eq("language", language)

        if q and q.strip():
            clean_q = q.strip()
            query = query.or_(f"title.ilike.%{clean_q}%,content.ilike.%{clean_q}%")

        if sort.lower() == "popular":
            query = query.order("likes_count", desc=True).order("created_at", desc=True)
        else:
            query = query.order("created_at", desc=True)

        res = query.execute()
        return [format_post_row(p, liked_ids) for p in (res.data or [])]
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/posts/popular")
async def list_popular_posts(
    limit: int = Query(3, ge=1, le=10),
    authorization: Optional[str] = Header(None)
):
    """
    Returns top popular published forum posts ranked by likes_count DESC, created_at DESC.
    Publicly accessible to guests and authenticated users.
    """
    user_id = try_get_optional_user_id(authorization)
    liked_ids = get_user_liked_post_ids(user_id)
    supabase = get_supabase()
    try:
        res = supabase.table("forum_posts").select(
            "id, user_id, author_name, category, title, content, language, likes_count, created_at, forum_comments(count)"
        ).order("likes_count", desc=True).order("created_at", desc=True).limit(limit).execute()
        return [format_post_row(p, liked_ids) for p in (res.data or [])]
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/posts")
async def create_post(req: PostCreateRequest, authorization: Optional[str] = Header(None)):
    """
    Creates a new student forum post.
    Requires a verified authenticated Supabase user session.
    """
    user, display_name, token = verify_authenticated_user(authorization)

    title = req.title.strip()
    content = req.content.strip()
    if not title or not content:
        raise HTTPException(status_code=400, detail="Post title and content cannot be empty.")

    author = (req.author_name or "").strip() or display_name
    supabase = get_supabase_for_user(token)
    try:
        res = supabase.table("forum_posts").insert({
            "user_id": user.id,
            "author_name": author,
            "category": req.category or "general",
            "title": title,
            "content": content,
            "language": req.language or "en"
        }).execute()
        row = res.data[0]
        row["replies_count"] = 0
        row["liked_by_me"] = False
        return row
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/posts/{post_id}")
async def get_post_detail(post_id: str, authorization: Optional[str] = Header(None)):
    """
    Gets post details along with ALL comments and nested replies from the database.
    Publicly accessible to guests and authenticated users.
    """
    user_id = try_get_optional_user_id(authorization)
    liked_ids = get_user_liked_post_ids(user_id)
    supabase = get_supabase()
    try:
        post_res = supabase.table("forum_posts").select("*").eq("id", post_id).single().execute()
        if not post_res.data:
            raise HTTPException(status_code=404, detail="Post not found.")

        comments_res = supabase.table("forum_comments").select(
            "id, post_id, user_id, parent_comment_id, author_name, content, created_at"
        ).eq("post_id", post_id).order("created_at", desc=False).execute()

        comments = comments_res.data or []
        data = dict(post_res.data)
        data["comments"] = comments
        data["replies_count"] = len(comments)
        data["liked_by_me"] = post_id in liked_ids
        return data
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/posts/{post_id}/comments")
async def add_comment(
    post_id: str,
    req: CommentCreateRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Adds a top-level comment or a nested reply (when parent_comment_id is provided).
    Requires a verified authenticated Supabase user session.
    """
    user, display_name, token = verify_authenticated_user(authorization)

    content = req.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Comment content cannot be empty.")

    public_client = get_supabase()
    parent_id = (req.parent_comment_id or "").strip() or None

    # Validate parent comment belongs to this post if provided
    if parent_id:
        try:
            parent_res = public_client.table("forum_comments").select("id, post_id").eq("id", parent_id).single().execute()
            if not parent_res.data or parent_res.data.get("post_id") != post_id:
                raise HTTPException(status_code=400, detail="Invalid parent comment reference.")
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=400, detail="Parent comment not found.")

    author = (req.author_name or "").strip() or display_name
    user_client = get_supabase_for_user(token)
    try:
        insert_data = {
            "post_id": post_id,
            "user_id": user.id,
            "author_name": author,
            "content": content,
            "parent_comment_id": parent_id
        }
        res = user_client.table("forum_comments").insert(insert_data).execute()
        return res.data[0]
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/posts/{post_id}/like")
async def toggle_like_post(
    post_id: str,
    authorization: Optional[str] = Header(None)
):
    """
    Toggles like/unlike for an authenticated user on a forum post.
    - Guests cannot like posts (returns HTTP 401).
    - Prevents duplicate likes via unique (post_id, user_id) constraint in forum_post_likes.
    - Syncs likes_count accurately in forum_posts.
    """
    user, _display_name, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)
    public_client = get_supabase()

    try:
        # Ensure post exists
        post_res = public_client.table("forum_posts").select("id, likes_count").eq("id", post_id).single().execute()
        if not post_res.data:
            raise HTTPException(status_code=404, detail="Post not found.")

        # Check if user already liked this post
        existing_res = user_client.table("forum_post_likes").select("id").eq("post_id", post_id).eq("user_id", user.id).execute()
        if existing_res.data and len(existing_res.data) > 0:
            # Unlike
            user_client.table("forum_post_likes").delete().eq("id", existing_res.data[0]["id"]).execute()
            liked = False
        else:
            # Like
            user_client.table("forum_post_likes").insert({
                "post_id": post_id,
                "user_id": user.id
            }).execute()
            liked = True

        # Sync exact like count via SECURITY DEFINER RPC
        new_count = post_res.data.get("likes_count") or 0
        try:
            rpc_res = user_client.rpc("sync_post_likes_count", {"target_post_id": post_id}).execute()
            if rpc_res.data is not None:
                new_count = rpc_res.data
        except Exception:
            new_count = max(0, new_count + (1 if liked else -1))

        return {
            "post_id": post_id,
            "liked": liked,
            "likes_count": new_count
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/posts/{post_id}")
async def update_post(
    post_id: str,
    req: PostUpdateRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Allows the post owner (or an admin) to edit their forum post.
    Enforced by both backend ownership check and Supabase RLS.
    """
    user, _display_name, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)

    update_fields = {}
    if req.title is not None:
        clean_title = req.title.strip()
        if not clean_title:
            raise HTTPException(status_code=400, detail="Post title cannot be empty.")
        update_fields["title"] = clean_title
    if req.content is not None:
        clean_content = req.content.strip()
        if not clean_content:
            raise HTTPException(status_code=400, detail="Post content cannot be empty.")
        update_fields["content"] = clean_content
    if req.category is not None and req.category in ("academics", "life", "jobs", "general"):
        update_fields["category"] = req.category

    if not update_fields:
        raise HTTPException(status_code=400, detail="No fields provided for update.")

    try:
        res = user_client.table("forum_posts").update(update_fields).eq("id", post_id).execute()
        if not res.data:
            raise HTTPException(status_code=403, detail="Forbidden: You can only edit your own posts.")
        return {"message": "Post updated successfully.", "post": res.data[0]}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/posts/{post_id}")
async def delete_post(
    post_id: str,
    authorization: Optional[str] = Header(None)
):
    """
    Allows the post owner (or an admin) to delete their forum post.
    """
    _user, _display_name, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)
    try:
        res = user_client.table("forum_posts").delete().eq("id", post_id).execute()
        if not res.data:
            raise HTTPException(status_code=403, detail="Forbidden: You can only delete your own posts.")
        return {"message": "Post deleted successfully."}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/comments/{comment_id}")
async def update_comment(
    comment_id: str,
    req: CommentUpdateRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Allows the comment owner (or an admin) to edit their comment or reply.
    """
    _user, _display_name, token = verify_authenticated_user(authorization)
    clean_content = (req.content or "").strip()
    if not clean_content:
        raise HTTPException(status_code=400, detail="Comment content cannot be empty.")

    user_client = get_supabase_for_user(token)
    try:
        res = user_client.table("forum_comments").update({"content": clean_content}).eq("id", comment_id).execute()
        if not res.data:
            raise HTTPException(status_code=403, detail="Forbidden: You can only edit your own comments.")
        return {"message": "Comment updated successfully.", "comment": res.data[0]}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/comments/{comment_id}")
async def delete_comment(
    comment_id: str,
    authorization: Optional[str] = Header(None)
):
    """
    Allows the comment owner (or an admin) to delete their comment or reply.
    """
    _user, _display_name, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)
    try:
        res = user_client.table("forum_comments").delete().eq("id", comment_id).execute()
        if not res.data:
            raise HTTPException(status_code=403, detail="Forbidden: You can only delete your own comments.")
        return {"message": "Comment deleted successfully."}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
