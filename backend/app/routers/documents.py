from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Header
from typing import Optional
from app.services.supabase_client import get_supabase, get_supabase_for_user
from app.services.pdf_processor import process_pdf_bytes

router = APIRouter(prefix="/api/documents", tags=["PDF Knowledge Base Management"])


def verify_admin_user(authorization: Optional[str]):
    """
    Verifies the caller's Supabase Bearer JWT and confirms they have role='admin'
    in public.profiles. Returns (user, access_token).
    - Missing/invalid token -> HTTP 401 Unauthorized
    - Non-admin user (e.g. student) -> HTTP 403 Forbidden
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Authentication required: Please sign in as an administrator to manage PDF documents."
        )
    token = authorization.replace("Bearer ", "", 1).strip()
    if not token:
        raise HTTPException(status_code=401, detail="Authentication token is missing.")

    supabase = get_supabase()
    try:
        user_res = supabase.auth.get_user(token)
        if not user_res or not user_res.user:
            raise HTTPException(status_code=401, detail="Invalid or expired session token.")
        user = user_res.user
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")

    # Verify administrator role in public.profiles
    try:
        prof_res = supabase.table("profiles").select("role, email").eq("id", user.id).single().execute()
        if not prof_res.data or prof_res.data.get("role") != "admin":
            raise HTTPException(
                status_code=403,
                detail="Forbidden: Only verified administrators can ingest or delete knowledge base PDFs."
            )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=403, detail="Forbidden: Unable to verify administrator role.")

    return user, token


@router.get("")
async def list_documents(authorization: Optional[str] = Header(None)):
    """
    Lists uploaded PDF documents and their chunk counts.
    Forwards the caller's JWT when provided so Supabase RLS ('TO authenticated')
    evaluates the user's session properly.
    """
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "", 1).strip()
        client = get_supabase_for_user(token) if token else get_supabase()
    else:
        client = get_supabase()

    try:
        docs_res = client.table("documents").select(
            "id, title, file_name, file_url, file_size, uploaded_by, created_at, document_chunks(count)"
        ).order("created_at", desc=True).execute()
        return docs_res.data or []
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/upload")
async def upload_pdf_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    authorization: Optional[str] = Header(None)
):
    """
    Uploads an official PDF document, extracts text with PyMuPDF, generates 768-dim
    vector embeddings, and indexes chunks into Supabase pgvector for RAG search.
    Strictly restricted to verified administrators (forwards admin JWT to Supabase RLS).
    """
    admin_user, token = verify_admin_user(authorization)

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    admin_client = get_supabase_for_user(token)
    doc_title = (title or "").strip() or file.filename.replace(".pdf", "").replace("-", " ").title()

    try:
        content_bytes = await file.read()
        file_size = len(content_bytes)
        if file_size == 0:
            raise HTTPException(status_code=400, detail="Uploaded PDF file is empty.")

        # 1. Extract text and generate 768-dim chunks BEFORE inserting metadata
        chunks = await process_pdf_bytes(content_bytes, file.filename)

        # 2. Insert document record using authenticated admin JWT (satisfies RLS public.is_admin())
        doc_res = admin_client.table("documents").insert({
            "title": doc_title,
            "file_name": file.filename,
            "file_url": f"local://{file.filename}",
            "file_size": file_size,
            "uploaded_by": admin_user.id
        }).execute()

        if not doc_res.data:
            raise RuntimeError("Failed to create document record in Supabase.")

        doc_id = doc_res.data[0]["id"]

        # 3. Store chunks into document_chunks in safe batches using admin JWT
        if chunks:
            records = [
                {
                    "document_id": doc_id,
                    "chunk_index": c["chunk_index"],
                    "content": c["content"],
                    "embedding": c["embedding"],
                    "metadata": c["metadata"]
                }
                for c in chunks
            ]
            batch_size = 50
            for i in range(0, len(records), batch_size):
                admin_client.table("document_chunks").insert(records[i : i + batch_size]).execute()

        return {
            "message": f"Document '{doc_title}' processed and indexed successfully.",
            "document_id": doc_id,
            "uploaded_by": admin_user.id,
            "chunks_created": len(chunks)
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF Processing failed: {str(e)}")


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    authorization: Optional[str] = Header(None)
):
    """
    Deletes a document and cascades deletion of its vector chunks.
    Strictly restricted to verified administrators.
    """
    _admin_user, token = verify_admin_user(authorization)
    admin_client = get_supabase_for_user(token)
    try:
        admin_client.table("documents").delete().eq("id", document_id).execute()
        return {"message": "Document and associated vector chunks deleted successfully."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
