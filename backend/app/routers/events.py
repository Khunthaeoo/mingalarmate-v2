from fastapi import APIRouter, HTTPException, Query, Header
from pydantic import BaseModel, EmailStr
from typing import Optional, Dict, Any
from datetime import datetime, timezone, timedelta
from app.services.supabase_client import get_supabase, get_supabase_for_user

router = APIRouter(prefix="/api/events", tags=["Event Management"])

# Taiwan Local Time (Asia/Taipei, UTC+8)
TAIPEI_TZ = timezone(timedelta(hours=8))


class EventCreateRequest(BaseModel):
    title: str
    description: str
    location: str
    event_date: datetime
    end_date: Optional[datetime] = None
    registration_deadline: Optional[datetime] = None
    organizer: str
    category: Optional[str] = "cultural"
    capacity: Optional[int] = None
    cover_image_url: Optional[str] = None


class EventRegisterRequest(BaseModel):
    student_name: Optional[str] = None
    student_email: Optional[EmailStr] = None


def to_aware_taipei(dt: Optional[datetime]) -> Optional[datetime]:
    """Ensures a datetime is timezone-aware, treating naive datetimes as Asia/Taipei (UTC+8)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=TAIPEI_TZ)
    return dt.astimezone(TAIPEI_TZ)


def parse_iso_dt(val: Any) -> Optional[datetime]:
    if not val:
        return None
    if isinstance(val, datetime):
        return to_aware_taipei(val)
    try:
        s = str(val).replace("Z", "+00:00")
        return to_aware_taipei(datetime.fromisoformat(s))
    except Exception:
        return None


def verify_authenticated_user(authorization: Optional[str]):
    """
    Verifies a Supabase Bearer JWT token and returns (user, token).
    Raises HTTP 401 if missing, malformed, or invalid/expired.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Please sign in to continue. Authentication is required for this action."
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
        return user_res.user, token
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token. Please sign in again."
        )


def try_get_optional_user(authorization: Optional[str]):
    """Attempts to resolve an optional Bearer token without raising if absent/invalid."""
    if not authorization or not authorization.startswith("Bearer "):
        return None, None, False
    token = authorization.replace("Bearer ", "", 1).strip()
    if not token:
        return None, None, False
    try:
        supabase = get_supabase()
        user_res = supabase.auth.get_user(token)
        if not user_res or not user_res.user:
            return None, None, False
        user = user_res.user
        is_admin = False
        try:
            prof = supabase.table("profiles").select("role").eq("id", user.id).single().execute()
            if prof.data and prof.data.get("role") == "admin":
                is_admin = True
        except Exception:
            pass
        return user, token, is_admin
    except Exception:
        return None, None, False


def check_user_is_admin(user_id: str) -> bool:
    try:
        supabase = get_supabase()
        prof = supabase.table("profiles").select("role").eq("id", user_id).single().execute()
        return bool(prof.data and prof.data.get("role") == "admin")
    except Exception:
        return False


def compute_event_status(ev: Dict[str, Any]) -> Dict[str, Any]:
    """
    Computes event registration status ('open', 'closed', 'full', 'ended', 'cancelled'),
    lifecycle status ('upcoming', 'ongoing', 'past', 'cancelled'),
    and available spaces using Taiwan local time (Asia/Taipei).
    """
    now = datetime.now(TAIPEI_TZ)
    start_dt = parse_iso_dt(ev.get("event_date"))
    end_dt = parse_iso_dt(ev.get("end_date")) or start_dt
    deadline_dt = parse_iso_dt(ev.get("registration_deadline"))
    db_status = (ev.get("status") or "active").lower()

    capacity = ev.get("capacity")
    registered_count = ev.get("registered_count") or 0
    available_spaces = max(0, capacity - registered_count) if capacity is not None else None

    if db_status == "cancelled":
        lifecycle_status = "cancelled"
        reg_status = "cancelled"
    else:
        if start_dt and now < start_dt:
            lifecycle_status = "upcoming"
        elif start_dt and end_dt and start_dt <= now <= end_dt:
            lifecycle_status = "ongoing"
        else:
            lifecycle_status = "past"

        if end_dt and now > end_dt:
            reg_status = "ended"
        elif deadline_dt and now > deadline_dt:
            reg_status = "closed"
        elif start_dt and now > start_dt:
            reg_status = "closed"
        elif capacity is not None and registered_count >= capacity:
            reg_status = "full"
        else:
            reg_status = "open"

    has_started = bool(start_dt and now >= start_dt)

    return {
        "status": db_status,
        "lifecycle_status": lifecycle_status,
        "registration_status": reg_status,
        "available_spaces": available_spaces,
        "has_started": has_started
    }


def enrich_event(ev: Dict[str, Any], user_id: Optional[str], is_admin: bool, user_reg_map: Dict[str, str]) -> Dict[str, Any]:
    computed = compute_event_status(ev)
    event_id = ev.get("id")
    reg_state = user_reg_map.get(event_id)
    is_registered = (reg_state == "registered")
    is_creator = bool(user_id and ev.get("created_by") == user_id)

    enriched = dict(ev)
    enriched.update(computed)
    enriched["is_registered"] = is_registered
    enriched["user_registration_status"] = reg_state
    enriched["can_cancel"] = bool(is_registered and not computed["has_started"] and computed["registration_status"] != "ended")
    enriched["is_creator"] = is_creator
    enriched["can_manage_registrations"] = bool(is_creator or is_admin)
    return enriched


@router.get("")
async def list_events(
    category: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None)
):
    """
    Lists upcoming and past published events with optional category filtering.
    Publicly accessible to guests and authenticated users.
    Includes user registration status and creator/admin flags when authenticated.
    """
    user, token, is_admin = try_get_optional_user(authorization)
    supabase = get_supabase()
    try:
        query = supabase.table("events").select("*").order("event_date", desc=False)
        if category and category != "all":
            query = query.eq("category", category)
        res = query.execute()
        events = res.data or []

        user_reg_map: Dict[str, str] = {}
        if user and token:
            try:
                user_client = get_supabase_for_user(token)
                regs = user_client.table("event_registrations").select("event_id, status").eq("user_id", user.id).execute()
                for row in (regs.data or []):
                    user_reg_map[row["event_id"]] = row.get("status", "registered")
            except Exception:
                pass

        return [enrich_event(ev, user.id if user else None, is_admin, user_reg_map) for ev in events]
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("")
async def create_event(req: EventCreateRequest, authorization: Optional[str] = Header(None)):
    """
    Publishes a new campus or cultural event with strict date/deadline validation.
    Requires a verified authenticated Supabase user session.
    """
    user, token = verify_authenticated_user(authorization)

    start_dt = to_aware_taipei(req.event_date)
    end_dt = to_aware_taipei(req.end_date)
    deadline_dt = to_aware_taipei(req.registration_deadline)

    # Validate date combinations
    if end_dt is not None and end_dt < start_dt:
        raise HTTPException(
            status_code=400,
            detail="Event end date and time cannot be earlier than the start date and time."
        )

    if deadline_dt is not None and deadline_dt >= start_dt:
        raise HTTPException(
            status_code=400,
            detail="Registration deadline must be before the event start date and time."
        )

    if req.capacity is not None and req.capacity < 1:
        raise HTTPException(
            status_code=400,
            detail="Maximum number of participants must be at least 1 (or leave blank for unlimited)."
        )

    title = req.title.strip()
    description = req.description.strip()
    location = req.location.strip()
    organizer = req.organizer.strip()
    if not title or not description or not location or not organizer:
        raise HTTPException(status_code=400, detail="Title, description, location, and organizer are required.")

    insert_payload: Dict[str, Any] = {
        "created_by": user.id,
        "title": title,
        "description": description,
        "location": location,
        "event_date": start_dt.isoformat(),
        "end_date": end_dt.isoformat() if end_dt else None,
        "registration_deadline": deadline_dt.isoformat() if deadline_dt else None,
        "organizer": organizer,
        "category": req.category or "cultural",
        "capacity": req.capacity,
        "cover_image_url": req.cover_image_url.strip() if req.cover_image_url else None,
        "registered_count": 0
    }

    supabase = get_supabase_for_user(token)
    try:
        res = supabase.table("events").insert(insert_payload).execute()
        created = res.data[0]
        is_admin = check_user_is_admin(user.id)
        return enrich_event(created, user.id, is_admin, {})
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/register")
async def register_for_event(
    event_id: str,
    req: EventRegisterRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Registers an authenticated user for a specific event.
    Enforces login, deadline, capacity, and prevents duplicate registrations.
    """
    user, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)
    public_client = get_supabase()

    # Resolve participant name and email from request or user profile
    student_name = (req.student_name or "").strip()
    student_email = str(req.student_email).strip() if req.student_email else (user.email or "")

    if not student_name:
        try:
            prof = public_client.table("profiles").select("full_name, email").eq("id", user.id).single().execute()
            if prof.data:
                student_name = (prof.data.get("full_name") or "").strip()
                if not student_email:
                    student_email = prof.data.get("email") or ""
        except Exception:
            pass
    if not student_name:
        meta = getattr(user, "user_metadata", None) or {}
        student_name = meta.get("full_name") or (student_email.split("@")[0] if student_email else "Student")

    try:
        ev_res = public_client.table("events").select("*").eq("id", event_id).single().execute()
        if not ev_res.data:
            raise HTTPException(status_code=404, detail="Event not found.")
        ev = ev_res.data

        computed = compute_event_status(ev)
        if computed["registration_status"] == "cancelled":
            raise HTTPException(status_code=400, detail="This event has been cancelled and is no longer accepting registrations.")
        if computed["registration_status"] == "ended":
            raise HTTPException(status_code=400, detail="This event has already ended.")
        if computed["registration_status"] == "closed":
            raise HTTPException(status_code=400, detail="Registration for this event is closed (deadline has passed).")
        if computed["registration_status"] == "full":
            raise HTTPException(status_code=400, detail="This event has reached its maximum participant capacity.")

        # Check existing registration for this user + event
        existing_res = user_client.table("event_registrations").select("id, status").eq("event_id", event_id).eq("user_id", user.id).execute()
        existing = existing_res.data[0] if existing_res.data else None

        if existing:
            if existing.get("status") == "registered":
                raise HTTPException(status_code=409, detail="You are already registered for this event.")
            # Re-activate previously cancelled registration
            user_client.table("event_registrations").update({
                "status": "registered",
                "student_name": student_name,
                "student_email": student_email,
                "updated_at": datetime.now(TAIPEI_TZ).isoformat()
            }).eq("id", existing["id"]).execute()
        else:
            user_client.table("event_registrations").insert({
                "event_id": event_id,
                "user_id": user.id,
                "student_name": student_name,
                "student_email": student_email,
                "status": "registered"
            }).execute()

        # Sync exact active count
        new_count = (ev.get("registered_count") or 0) + 1
        try:
            rpc_res = user_client.rpc("sync_event_registered_count", {"target_event_id": event_id}).execute()
            if rpc_res.data is not None:
                new_count = rpc_res.data
        except Exception:
            pass

        return {
            "message": "Registration confirmed! You are now registered for this event.",
            "event_id": event_id,
            "status": "registered",
            "registered_count": new_count
        }
    except HTTPException:
        raise
    except Exception as e:
        err_msg = str(e)
        if "duplicate key" in err_msg.lower() or "23505" in err_msg:
            raise HTTPException(status_code=409, detail="You are already registered for this event.")
        raise HTTPException(status_code=400, detail=err_msg)


@router.delete("/{event_id}/register")
async def cancel_event_registration(
    event_id: str,
    authorization: Optional[str] = Header(None)
):
    """
    Allows an authenticated user to cancel their own registration before the event starts.
    """
    user, token = verify_authenticated_user(authorization)
    user_client = get_supabase_for_user(token)
    public_client = get_supabase()

    try:
        ev_res = public_client.table("events").select("*").eq("id", event_id).single().execute()
        if not ev_res.data:
            raise HTTPException(status_code=404, detail="Event not found.")
        ev = ev_res.data

        computed = compute_event_status(ev)
        if computed["has_started"] or computed["registration_status"] == "ended":
            raise HTTPException(status_code=400, detail="Cancellation is not allowed after the event has started or ended.")

        existing_res = user_client.table("event_registrations").select("id, status").eq("event_id", event_id).eq("user_id", user.id).execute()
        if not existing_res.data or existing_res.data[0].get("status") != "registered":
            raise HTTPException(status_code=404, detail="No active registration found for this event.")

        user_client.table("event_registrations").update({
            "status": "cancelled",
            "updated_at": datetime.now(TAIPEI_TZ).isoformat()
        }).eq("id", existing_res.data[0]["id"]).execute()

        new_count = max(0, (ev.get("registered_count") or 1) - 1)
        try:
            rpc_res = user_client.rpc("sync_event_registered_count", {"target_event_id": event_id}).execute()
            if rpc_res.data is not None:
                new_count = rpc_res.data
        except Exception:
            pass

        return {
            "message": "Your registration has been cancelled.",
            "event_id": event_id,
            "status": "cancelled",
            "registered_count": new_count
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{event_id}/registrations")
async def list_event_registrations(
    event_id: str,
    search: Optional[str] = Query(None, description="Search participant by name or email"),
    status: Optional[str] = Query(None, description="Filter by status: registered, cancelled, or all"),
    sort: str = Query("desc", description="Sort by registration date: desc or asc"),
    authorization: Optional[str] = Header(None)
):
    """
    Returns registered participants for an event.
    Strict Permission Enforcement:
    - Allowed ONLY for the event's creator (created_by == user.id) OR platform Admins.
    - Returns HTTP 401 for unauthenticated users and HTTP 403 for other users.
    """
    user, token = verify_authenticated_user(authorization)
    public_client = get_supabase()

    try:
        ev_res = public_client.table("events").select("*").eq("id", event_id).single().execute()
        if not ev_res.data:
            raise HTTPException(status_code=404, detail="Event not found.")
        ev = ev_res.data

        is_creator = (ev.get("created_by") == user.id)
        is_admin = check_user_is_admin(user.id)

        if not (is_creator or is_admin):
            raise HTTPException(
                status_code=403,
                detail="Forbidden: Only the event creator or an administrator can view registered participants."
            )

        user_client = get_supabase_for_user(token)
        query = user_client.table("event_registrations").select(
            "id, event_id, user_id, student_name, student_email, status, created_at, updated_at"
        ).eq("event_id", event_id)

        if status and status.lower() in ["registered", "cancelled"]:
            query = query.eq("status", status.lower())

        if search and search.strip():
            q = search.strip()
            query = query.or_(f"student_name.ilike.%{q}%,student_email.ilike.%{q}%")

        desc = (sort.lower() != "asc")
        query = query.order("created_at", desc=desc)
        regs_res = query.execute()
        participants = regs_res.data or []

        # Compute summary counts
        all_regs_res = user_client.table("event_registrations").select("status").eq("event_id", event_id).execute()
        all_rows = all_regs_res.data or []
        active_registered = sum(1 for r in all_rows if r.get("status", "registered") == "registered")
        cancelled_count = sum(1 for r in all_rows if r.get("status") == "cancelled")

        capacity = ev.get("capacity")
        available_spaces = max(0, capacity - active_registered) if capacity is not None else None
        computed = compute_event_status(ev)

        return {
            "event": {
                "id": ev.get("id"),
                "title": ev.get("title"),
                "event_date": ev.get("event_date"),
                "end_date": ev.get("end_date"),
                "registration_deadline": ev.get("registration_deadline"),
                "capacity": capacity,
                "total_registered": active_registered,
                "cancelled_count": cancelled_count,
                "available_spaces": available_spaces,
                "registration_status": computed["registration_status"]
            },
            "participants": participants,
            "total_matching": len(participants)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
