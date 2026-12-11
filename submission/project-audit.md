# MingalarMate — Project Technical Audit (Phase 1)

**Audit Date:** 2026-12-11  
**Project Root:** `D:\Generative AI\MingalarMate`  
**Audit Scope:** Full inspection of frontend HTML/CSS/JS, FastAPI backend, Supabase migrations, AI/RAG services, and local configuration (no secrets exposed, no database changes performed).

---

## 1. Project Architecture & Technology Stack

MingalarMate is a **decoupled static-frontend + FastAPI-backend + Supabase Cloud** web application designed for Myanmar and international students studying and living in Taiwan.

| Layer | Technology | Version / Details |
| :--- | :--- | :--- |
| **Frontend** | Semantic HTML5, CSS3, Vanilla JavaScript | Zero frontend framework, zero build step; GitHub Pages compatible |
| **Interface Localization** | Custom `I18nManager` (`assets/js/i18n.js`) | UI-only JSON dictionaries (`/locales/en.json`, `zh-TW.json`, `my.json`, 145 keys each); main content remains in English / original language |
| **Backend API** | Python + FastAPI + Uvicorn | `fastapi>=0.110.0`, `uvicorn[standard]>=0.28.0`, `pydantic>=2.6.0`, `httpx>=0.27.0` |
| **Database & Vector Store** | Supabase Cloud PostgreSQL + `pgvector` | Managed PostgreSQL with Row Level Security (RLS) and 768-dim vector search RPC |
| **Authentication & Storage** | Supabase Auth (JWT) + Supabase Storage | Email/password signup/login, Bearer JWT verification on FastAPI, `avatars` bucket (Migration 006) |
| **AI Chat LLM** | Groq Cloud API — `openai/gpt-oss-120b` | Called via `https://api.groq.com/openai/v1/chat/completions` (`temperature=0.3`, `max_tokens=1024`) |
| **Embedding Pipeline** | Google Gemini `models/text-embedding-004` (primary in code) + Local 768-dim n-gram hash fallback (active in current `.env`) | Outputs 768-dimensional normalized vectors (`VECTOR_DIM = 768`) |
| **PDF Text Extraction** | PyMuPDF (`pymupdf` / `fitz`) | `PyMuPDF>=1.24.0`, page-by-page text extraction in `backend/app/services/pdf_processor.py` |

---

## 2. Frontend Pages & Implemented Features

10 HTML pages in total (1 root homepage + 9 nested pages under `pages/`), sharing `assets/css/style.css`, `assets/js/i18n.js`, `assets/js/main.js`, `assets/js/auth.js`, and `assets/js/chat.js`:

1. **`index.html` (Home)** — Welcoming hero section, 4 core guide cards, 4-step student journey roadmap, official resource callouts, shared 5-item top nav (`Home`, `Study`, `Living`, `Jobs`, `About`), slide-out role-based sidebar, shared Contact Us & Feedback footer, and floating AI Assistant launcher. *(Note: YouTube demo video link is not yet added to the homepage.)*
2. **`pages/study-in-taiwan.html`** — Beginner-friendly overview of Taiwan higher education, admission cycles, scholarships, and official MOE/Study in Taiwan links.
3. **`pages/living-in-taiwan.html`** — Guidance on ARC, National Health Insurance (NHI), housing, mobile SIM cards, and transportation.
4. **`pages/part-time-jobs.html`** — Ministry of Labor work permit rules, 20-hour/week semester cap, EZ Work Taiwan guidance, and legal disclaimer.
5. **`pages/about.html`** — Project story ("Mingalarba" + "Mate"), target audience, independent-project disclaimer, and future roadmap.
6. **`pages/information-center.html`** — Searchable, category-filtered student articles fetched from FastAPI/Supabase (`education`, `visa-residence`, `part-time-jobs`, `accommodation`, `transportation`, `daily-life`).
7. **`pages/community-forum.html`** — Publicly readable posts & nested replies; Popular Posts section ranked by real `likes_count`; Latest / Most Popular sorting; authenticated post creation, commenting, nested replying, and unique per-user likes (`forum_post_likes`).
8. **`pages/events.html`** — Campus & cultural events with Taiwan local time (`Asia/Taipei`) date/time pickers, registration deadline & capacity enforcement, status badges (`Open`, `Closed`, `Full`, `Ended`, `Cancelled`), authenticated RSVP/Cancel, and creator/admin Manage Registrations modal with search, filter, sort, and CSV export.
9. **`pages/profile.html`** — Student profile viewing/editing (display name, nationality, university, department, academic year, bio, languages, social links, privacy toggles), avatar upload/remove (JPG/PNG/WebP), and 4-tab **My Activity** (`My Forum Posts`, `My Comments & Replies`, `Events I Created`, `Events I Registered For`).
10. **`pages/admin.html`** — Admin-only dashboard (guarded by JWT + `profiles.role = 'admin'`) with 5 management tabs: Registered Students (with User Activity modal), Complete Event Management (All/Upcoming/Ongoing/Past/Cancelled + edit/cancel/delete), Published Articles CRUD, PDF Knowledge Base (RAG ingestion & deletion), and Feedback & Reviews.

---

## 3. Backend Structure & API Endpoints

FastAPI application (`backend/app/main.py`, version `2.0.0`) with **9 routers** and **47 API endpoints** plus 2 health endpoints:

- **Health (`main.py`):** `GET /`, `GET /health`
- **Auth (`routers/auth.py`):** `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`
- **Profiles (`routers/profiles.py`):** `GET /api/profiles/me`, `PUT /api/profiles/me`, `POST /api/profiles/me/avatar`, `DELETE /api/profiles/me/avatar`, `GET /api/profiles/me/activity`, `GET /api/profiles/{user_id}`
- **Articles (`routers/articles.py`):** `GET /api/articles`, `GET /api/articles/categories/all`, `GET /api/articles/{slug_or_id}`, `POST /api/articles`, `DELETE /api/articles/{article_id}`
- **Documents / RAG Ingestion (`routers/documents.py`):** `GET /api/documents`, `POST /api/documents/upload`, `DELETE /api/documents/{document_id}` (admin JWT forwarded to Supabase RLS)
- **AI Chat (`routers/chat.py`):** `POST /api/chat/message`, `GET /api/chat/sessions`, `POST /api/chat/feedback`
- **Community Forum (`routers/forum.py`):** `GET /api/forum/posts`, `GET /api/forum/posts/popular`, `POST /api/forum/posts`, `GET /api/forum/posts/{post_id}`, `POST /api/forum/posts/{post_id}/comments`, `POST /api/forum/posts/{post_id}/like`, `PUT /api/forum/posts/{post_id}`, `DELETE /api/forum/posts/{post_id}`, `PUT /api/forum/comments/{comment_id}`, `DELETE /api/forum/comments/{comment_id}`
- **Events (`routers/events.py`):** `GET /api/events`, `POST /api/events`, `POST /api/events/{event_id}/register`, `DELETE /api/events/{event_id}/register`, `GET /api/events/{event_id}/registrations`
- **Website Feedback (`routers/feedback.py`):** `POST /api/feedback` (supports guests and authenticated users)
- **Admin (`routers/admin.py`):** `GET /api/admin/metrics`, `GET /api/admin/users`, `GET /api/admin/users/{user_id}/activity`, `POST /api/admin/set-role`, `GET/POST/PUT/PATCH/DELETE /api/admin/articles...`, `GET/PUT/PATCH/DELETE /api/admin/events...`, `GET/PATCH /api/admin/feedback...`

---

## 4. Supabase Integration & Database Migrations

- **Client pattern (`backend/app/services/supabase_client.py`):** Uses `SUPABASE_URL` + `SUPABASE_ANON_KEY` for public reads, and `get_supabase_for_user(access_token)` to forward the authenticated user's JWT so Supabase PostgreSQL **Row Level Security (RLS)** enforces permissions at the database layer. No service-role key is exposed in frontend code.
- **SQL Migrations (`backend/migrations/`):**
  1. `001_create_forum_and_events_tables.sql` — Forum posts, comments, events, event registrations *(Applied)*
  2. `002_rls_policies_auth_and_admin.sql` — Auth & admin RLS policies *(Applied)*
  3. `003_seed_forum_and_events.sql` — Initial seed records *(Applied)*
  4. `004_events_deadlines_replies_and_likes.sql` — Event start/end/deadline columns, nested `parent_comment_id`, `forum_post_likes` unique constraint & count triggers *(Applied)*
  5. `005_admin_events_status_and_site_feedback.sql` — Event `status` column, `site_feedback` table & RLS *(Applied)*
  6. `006_student_profiles_avatars_and_comment_edit.sql` — Extended profile columns (`avatar_url`, `nationality`, `university`, `department`, `academic_year`, `bio`, `languages`, `social_links`, privacy booleans), `avatars` Storage bucket & RLS, comment edit policy *(Status: Please confirm whether applied in Supabase SQL Editor)*

---

## 5. AI Assistant & RAG Implementation (Exact Code-Verified Flow)

### Request Flow (`assets/js/chat.js` → `routers/chat.py` → `services/rag_service.py`)
1. User enters a question in the floating AI chat widget (`chat.js`), which sends `POST /api/chat/message` with `{ message, session_id, language }` (and optional `Authorization: Bearer <token>`).
2. `chat.py` loads up to 6 recent messages if `session_id` exists (or creates a `chat_sessions` row for authenticated users).
3. `rag_service.py` executes hybrid retrieval:
   - Calls `generate_embedding(user_query)` to create a 768-dimensional vector.
   - Calls Supabase RPC `match_document_chunks(query_embedding, match_threshold=0.35, match_count=4)` to search ingested PDF chunks in `pgvector`.
   - Performs multilingual keyword/topic matching (`en`, `my`, `zh-TW`) against published `articles` across 6 categories (`part-time-jobs`, `visa-residence`, `education`, `accommodation`, `daily-life`, `transportation`).
   - Falls back to 2 baseline published articles if no context matched.
4. `rag_service.py` builds the LLM prompt containing:
   - `SYSTEM_PROMPT` (role, grounding in `[CONTEXT]`, hallucination guardrail advising verification with OIA/NIA/MOL/MOE).
   - `_build_language_directive(normalized_lang)` enforcing English, Burmese Unicode, or Taiwan Traditional Chinese while allowing explicit user language overrides.
   - Retrieved `[CONTEXT]` + last 4 conversation turns + user question.
5. Sends request to **Groq Cloud API** (`https://api.groq.com/openai/v1/chat/completions`) using model **`openai/gpt-oss-120b`**.
6. Returns `{ answer, sources, model }` and persists messages to `chat_messages` if a session exists.

### Exact AI Models & Configuration Audit (Verified from Source & `.env` Presence)
- **LLM (Active & Verified Live):** `openai/gpt-oss-120b` hosted on **Groq Cloud** (`GROQ_API_KEY` is configured in `backend/.env`).
- **Embedding Model (Code vs. Current Local Runtime):**
  - *Code supports:* Google Gemini `models/text-embedding-004` (768-dim) via `generativelanguage.googleapis.com`.
  - *Current local `.env` status:* `GOOGLE_API_KEY` is currently empty/placeholder, so `embedding_service.py` automatically uses its built-in **local deterministic 768-dimensional multi-hash n-gram L2-normalized vector generator** (`generate_local_embedding()`).
- **PDF Ingestion (`pdf_processor.py`):** Uses **PyMuPDF** (`fitz`) to extract text page-by-page and splits paragraphs into chunks `< 600` characters before embedding and saving to `documents` and `document_chunks`.
- **Minor Code Discrepancies Found During Audit:**
  1. `backend/app/main.py` line 47 still displays `"llm_engine": "Groq Llama 3.3"` in the `GET /` JSON metadata, whereas `rag_service.py` actually calls `openai/gpt-oss-120b`.
  2. `pdf_processor.py` line 34 comment mentions `"100 char overlap"`, while the actual chunking loop appends paragraphs up to 600 chars without overlapping characters between chunks.

---

## 6. Feature Status Matrix (Honest Assessment)

| Feature | Status | Notes |
| :--- | :--- | :--- |
| Static 5-page student guides (`Home`, `Study`, `Living`, `Jobs`, `About`) | **Complete** | Responsive HTML5/CSS3, GitHub Pages ready |
| Clean 5-item top nav + Role-based slide-out sidebar | **Complete** | Guests / Students / Admins see appropriate links |
| Simplified UI-only multilingual switching (`en`, `zh-TW`, `my`) | **Complete** | 145 keys, 0 missing keys; main content stays in English |
| Supabase Auth (Register, Login, Logout, JWT) | **Complete** | Works locally via `auth.js` + FastAPI |
| Information Center (Search & Category Filter) | **Complete** | Connected to Supabase `articles` |
| AI Assistant + Hybrid RAG + Source Citations | **Complete (Local)** | Verified live in `en`, `my`, `zh-TW` via Groq `openai/gpt-oss-120b`; uses local 768-dim fallback embeddings until `GOOGLE_API_KEY` is added |
| Community Forum (Posts, Nested Replies, Unique Likes, Popular Posts) | **Complete (Local)** | Verified against Supabase tables & RLS |
| Campus Events (Taiwan Time pickers, Deadlines, RSVP, Manage Registrations + CSV) | **Complete (Local)** | Verified against Supabase tables & RLS |
| Admin Dashboard (Users, Events, Articles, PDF RAG Upload, Feedback) | **Complete (Local)** | PDF RLS bug fixed via JWT forwarding; Admin Setup Guide SQL removed |
| Shared Footer Contact Us & Website Feedback | **Complete (Local)** | Saves to `site_feedback` in Supabase; placeholder email `contact@mingalarmate.example` should be replaced if desired |
| Student Profile, Avatar Upload & 4-Tab My Activity | **Implemented (Confirm Migration 006)** | Code ready; requires Migration `006` executed in Supabase SQL Editor to enable extended profile columns & `avatars` Storage bucket |
| Homepage YouTube Demo Video Link (< 3 min) | **Pending User Input** | Requires user to record/upload video and provide URL |
| Cloud Backend Deployment (for live GitHub Pages AI/API calls) | **Not Yet Deployed** | Currently runs locally on `http://127.0.0.1:8000` |

---

## 7. Current Known Limitations

1. **Embedding Quality without `GOOGLE_API_KEY`:** Without a configured Google Gemini API key, `embedding_service.py` uses lexical n-gram hash vectors rather than true neural semantic embeddings (meaning synonym/cross-lingual vector matching in `document_chunks` is weaker than with `text-embedding-004`, though multilingual topic matching on `articles` compensates well).
2. **Localhost Backend Dependency:** Full-stack features (AI Assistant, Forum, Events, Profile, Admin, Feedback) require the FastAPI backend (`127.0.0.1:8000`) to be running locally until deployed to a cloud service.
3. **UI-Only Translation Scope:** Main guide prose and user-generated posts remain in English or their original author language by design; users needing full-page translation can use browser translation tools.
4. **Placeholder Contact Email:** `SITE_CONTACT_CONFIG.email` in `assets/js/main.js` is currently set to `contact@mingalarmate.example` and should be updated to a real email address if desired.
5. **Minor Metadata Discrepancies:** `GET /` still says `"Groq Llama 3.3"` instead of `openai/gpt-oss-120b`, and `pdf_processor.py` chunking does not implement the 100-char overlap mentioned in its comment.
