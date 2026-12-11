# MingalarMate — Deployment Readiness & External Access Checklist

**Audit Date:** 2026-12-11  
**Current State:** Frontend works statically on GitHub Pages (Version 1 guides), while all full-stack features (AI Assistant, Information Center articles, Community Forum, Campus Events, Student Profiles, Admin Console, Feedback) currently point to `http://127.0.0.1:8000/api` (localhost only).

---

## 1. Frontend API Base URL Audit (Updated After Render Prep)

All frontend API calls are now centralized via **`assets/js/main.js`** (`LOCAL_API_BASE_URL` vs. `PRODUCTION_API_BASE_URL`), guaranteeing that **`127.0.0.1` is NEVER called in production**:

| File | Current API Configuration | Behavior |
| :--- | :--- | :--- |
| `assets/js/main.js` | `LOCAL_API_BASE_URL = 'http://127.0.0.1:8000/api'`, `PRODUCTION_API_BASE_URL = ''` | Automatically sets `window.MINGALARMATE_API_URL` to `127.0.0.1:8000/api` on localhost/file, and `PRODUCTION_API_BASE_URL` (or `localStorage`) on Render / GitHub Pages |
| `assets/js/chat.js` | Reads `localStorage` → `window.MINGALARMATE_API_URL` → `127.0.0.1` only on local hostnames | Never falls back to `127.0.0.1` on deployed domains |
| `pages/admin.html`, `community-forum.html`, `events.html`, `information-center.html`, `profile.html` | `const API_BASE = window.MINGALARMATE_API_URL \|\| '';` | Unified across all 5 interactive pages (removed old `localhost:8000` inconsistency) |

> **Full Render Setup Steps:** See [render-deployment-guide.md](file:///D:/Generative%20AI/MingalarMate/submission/render-deployment-guide.md) and [render.yaml](file:///D:/Generative%20AI/MingalarMate/render.yaml).

> **Important Note on Supabase Direct Auth (`assets/js/auth.js`):**  
> Login and registration in `assets/js/auth.js` connect directly to your Supabase Cloud project URL using the public anon key, so Auth itself already reaches Supabase from anywhere — **only the FastAPI backend API URL needs cloud deployment** for external users to use AI Chat, Forum, Events, Profiles, Articles, Feedback, and Admin features.

---

## 2. What Is Needed to Make the Full App Work Outside Your Computer

If you later choose to deploy the full application publicly (do **not** deploy until you approve):

1. **Deploy the FastAPI Backend (`backend/`) to a Cloud Host (HTTPS):**
   - Suitable free/student-friendly hosts: **Render**, **Railway**, **Fly.io**, or **Google Cloud Run**.
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Python dependencies: `backend/requirements.txt` (includes `fastapi`, `uvicorn`, `supabase`, `httpx`, `PyMuPDF`, `pydantic-settings`, `python-multipart`).
2. **Configure Environment Variables on the Cloud Host (Never in GitHub):**
   - `SUPABASE_URL` — your existing Supabase Cloud URL
   - `SUPABASE_ANON_KEY` — your Supabase anon key
   - `GROQ_API_KEY` — your Groq Cloud API key (`openai/gpt-oss-120b`)
   - `GOOGLE_API_KEY` *(optional)* — add if you want `models/text-embedding-004` instead of the local 768-dim fallback
   - `ENVIRONMENT=production`
   - `FRONTEND_URL` — comma-separated allowed origins including your GitHub Pages URL (e.g. `https://<username>.github.io`)
3. **Configure Frontend Production API URL:**
   - Once the backend has a public HTTPS URL (e.g. `https://mingalarmate-api.onrender.com/api`), set `window.MINGALARMATE_API_URL` in one shared script (e.g. top of `assets/js/main.js` or a tiny `assets/js/config.js` loaded before page scripts) when `window.location.hostname` is not `localhost` / `127.0.0.1`, so local development keeps using `127.0.0.1:8000` while GitHub Pages automatically calls the cloud backend!
4. **Harden Backend CORS & Admin Metrics Before Public Exposure:**
   - In `backend/app/main.py`, replace `allow_origin_regex=r"https?://.*"` with explicit production origins from `FRONTEND_URL`.
   - Require `verify_admin_user()` on `GET /api/admin/metrics` so aggregate counts are admin-only.
5. **Verify Supabase Auth Redirect URLs:**
   - In Supabase Dashboard → **Authentication → URL Configuration**, ensure your GitHub Pages URL is listed under **Site URL** / **Redirect URLs** if email confirmation links are enabled.
6. **Keep `.env` Excluded from Git:**
   - Confirm `backend/.env` is listed in `.gitignore` and never committed to GitHub.
