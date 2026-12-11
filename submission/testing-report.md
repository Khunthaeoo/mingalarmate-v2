# MingalarMate — Phase 2 Comprehensive Verification & Testing Report

**Verification Date:** 2026-12-11  
**Environment:** Windows Localhost — Frontend (`http://127.0.0.1:5500`), FastAPI Backend (`http://127.0.0.1:8000`), Supabase Cloud (`ostgjholyutdafvgwivp.supabase.co`), Groq Cloud (`openai/gpt-oss-120b`).

> **Verification Principle:** Every item below is strictly labeled **PASS**, **PASS WITH CAVEAT**, **FAIL**, or **NOT TESTED** based only on actually executed checks. No result was assumed or fabricated.

---

## 1. Feature-by-Feature Verification Matrix

| # | Module / Feature | Test Case | Status | Evidence / Notes |
| :---: | :--- | :--- | :---: | :--- |
| 1 | **Static Frontend & Navigation** | All 10 HTML pages return HTTP 200 on `127.0.0.1:5500`; 4 shared JS files pass `node --check` | **PASS** | Verified via automated script & `node --check` |
| 2 | **Multilingual Interface (UI-Only)** | `locales/en.json`, `zh-TW.json`, `my.json` valid UTF-8, 145 keys each, 0 missing `data-i18n` references | **PASS** | Automated key-parity check passed (128 referenced UI keys, 0 missing) |
| 3 | **Multilingual Interface (Browser UX)** | Switching `English` / `繁體中文` / `မြန်မာ` persists across navigation & refresh while main prose stays English | **NOT TESTED** | Requires manual browser check |
| 4 | **Backend Health & LLM Metadata** | `GET http://127.0.0.1:8000/` returns `"status": "online"` and `"llm_engine": "Groq openai/gpt-oss-120b"` | **PASS** | Verified after fixing stale `"Groq Llama 3.3"` label in `backend/app/main.py` |
| 5 | **Information Center (Backend)** | `GET /api/articles` returns published articles from Supabase | **PASS** | Returned HTTP 200 with 7 published articles |
| 6 | **Information Center (Browser UI)** | Search input & 6 category pills filter articles cleanly in browser | **NOT TESTED** | Requires manual browser check |
| 7 | **AI Assistant & RAG (Articles + Guardrail)** | Live queries across `en`, `zh-TW`, `my` + hallucination guardrail (after `max_tokens=1800` & `[:1200]` context update) | **PASS** | All re-tested `en`, `zh-TW`, and `my` responses completed full sentences with citations (zero truncation); guardrail passed on out-of-scope queries |
| 8 | **AI Assistant & RAG (Uploaded PDF)** | Upload an official PDF and retrieve its chunk via `match_document_chunks` in an AI answer | **NOT TESTED** | Currently `0` PDFs indexed in Supabase (`GET /api/documents` = 0); requires Admin upload & live query |
| 9 | **Embedding Pipeline** | Verify active implementation, 768-dim output, and ingestion/query compatibility | **PASS WITH CAVEAT** | Output confirmed `768` dims (L2 norm `0.999997`), compatible across ingestion & retrieval; currently running local n-gram fallback because `GOOGLE_API_KEY` is not set |
| 10 | **Registration & Login (Auth)** | Register new student, sign in, persist session, sign out in browser | **NOT TESTED** | Requires manual browser test with test account |
| 11 | **Protected API Auth Guards** | Unauthenticated `GET /api/profiles/me`, `/api/profiles/me/activity`, `/api/admin/users`, `/api/admin/events`, `/api/admin/feedback` rejected with HTTP 401 | **PASS** | All 5 returned HTTP 401 (`Authentication required`) |
| 12 | **Admin Metrics Auth Guard (`GET /api/admin/metrics`)** | Unauthenticated (`401`), invalid token (`401`), non-admin student (`403`), authorized admin (`200`, unchanged format) | **PASS (Live 401 + Unit 403/200) / Manual Admin Browser Check Pending** | Fixed with `verify_admin(authorization)`. Live HTTP confirmed 401 for missing/invalid tokens; unit test confirmed 403 for student & 200 with exact 7-key format for admin. |
| 13 | **Student Profiles & Migration 006 (Schema)** | Read-only check that Migration 006 columns (`avatar_url`, `nationality`, `department`, `academic_year`, `bio`, `languages`, `social_links`, `privacy_settings`) exist in `public.profiles` | **PASS** | Read-only SELECT succeeded against Supabase Cloud |
| 14 | **Student Profiles (Browser E2E)** | Profile editing, avatar upload/remove (`avatars` bucket), privacy toggles, and 4-tab My Activity | **NOT TESTED** | Requires signed-in manual browser test (see Section 2 checklist below) |
| 15 | **Community Forum (Read APIs)** | `GET /api/forum/posts` (5 posts) & `GET /api/forum/posts/popular` (3 posts) return HTTP 200 | **PASS** | Verified live against Supabase |
| 16 | **Community Forum (Write / Comments / Nested Replies / Likes)** | Create post, submit comment & nested reply, refresh persistence, unique per-user like toggle | **NOT TESTED** | Requires signed-in manual browser test |
| 17 | **Campus Events (Read API)** | `GET /api/events` returns published events from Supabase | **PASS** | Returned HTTP 200 with 5 events |
| 18 | **Campus Events (Create / RSVP / Cancel / CSV)** | Taiwan Time pickers, deadline/capacity validation, register/cancel, Manage Registrations + CSV export | **NOT TESTED** | Requires signed-in manual browser test |
| 19 | **Admin Dashboard (Browser E2E)** | Sign in as Admin → verify all 5 tabs (`Users`, `Events`, `Articles`, `PDF RAG`, `Feedback`) + verify ordinary student is blocked | **NOT TESTED** | Requires manual browser test with both Admin and Student accounts |
| 20 | **Website Feedback (Footer)** | Guest feedback form validation & Supabase `site_feedback` persistence | **PASS (API) / NOT TESTED (Browser UI)** | Backend `POST /api/feedback` previously verified HTTP 200; visual form submission in browser needs manual confirmation |

---

## 2. Student Profile & Migration 006 Confirmation Checklist

A read-only check confirmed that the 9 new columns from `backend/migrations/006_student_profiles_avatars_and_comment_edit.sql` **already exist** in `public.profiles`. Please complete these manual checks in your browser (`http://127.0.0.1:5500/pages/profile.html`) to confirm full end-to-end functionality:

- [ ] **Migration 006 Storage Bucket:** In Supabase Dashboard → **Storage**, confirm the public `avatars` bucket exists (2MB limit, `image/jpeg`, `image/png`, `image/webp`) with the 4 owner-only RLS policies. *(If the `avatars` bucket is missing, run only Sections 3 & 4 of `006_student_profiles_avatars_and_comment_edit.sql` in Supabase SQL Editor — it is idempotent and safe.)*
- [ ] **Profile Editing:** Sign in → open `pages/profile.html` → click **Edit Profile** → update university, department, academic year, bio, and languages → save and refresh to confirm persistence.
- [ ] **Avatar Upload & Remove:** Click **Change Photo** → upload a JPG/PNG/WebP image (< 2MB) → confirm avatar displays in profile and header → test **Remove Photo**.
- [ ] **Privacy Settings:** Toggle off optional fields (e.g. nationality/social links) → open your public profile URL (`pages/profile.html?user=<your-id>`) in an incognito window → confirm private email is hidden and privacy toggles are respected.
- [ ] **My Activity (4 Tabs):** Confirm `My Forum Posts`, `My Comments & Replies`, `Events I Created`, and `Events I Registered For` all load real Supabase records without console errors.

---

## 3. Verified Fixes Completed

1. **`backend/app/main.py` (line 47):** Updated `"llm_engine": "Groq Llama 3.3"` → `"llm_engine": "Groq openai/gpt-oss-120b"`.
2. **`backend/app/services/pdf_processor.py` (line 34):** Corrected the chunking comment to match `< 600` chars per chunk with no cross-chunk overlap.
3. **`backend/app/routers/admin.py` (`GET /api/admin/metrics`):** Added `await verify_admin(authorization)` and JWT forwarding (`get_supabase_for_user(token)`).
4. **`backend/app/services/rag_service.py`:** Increased `max_tokens` (`1024` → `1800`) and retrieved article context (`[:400]` / `[:350]` → `[:1200]`) while preserving `openai/gpt-oss-120b`, embeddings, and guardrails.
5. **`assets/js/main.js`:** Replaced placeholder contact email with `s113321056@mail1.ncnu.edu.tw` and added centralized `LOCAL_API_BASE_URL` (`http://127.0.0.1:8000/api`) vs. `PRODUCTION_API_BASE_URL` configuration (never falls back to `127.0.0.1` in production).
6. **`assets/js/chat.js` & 5 interactive pages (`admin.html`, `community-forum.html`, `events.html`, `information-center.html`, `profile.html`):** Removed hardcoded `localhost`/`127.0.0.1` production fallbacks so all pages cleanly use `window.MINGALARMATE_API_URL`.
7. **Render Deployment Files Created:** `render.yaml` and `submission/render-deployment-guide.md`.
