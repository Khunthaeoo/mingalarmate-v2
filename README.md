# MingalarMate — Taiwan Student Guide & AI Companion

> **An empathetic, AI-powered multilingual student information and community platform for Myanmar and international students studying and living in Taiwan.**

---

## 1. Project Overview

**MingalarMate** bridges administrative, linguistic, and lifestyle challenges for international students in Taiwan (with initial focus on National Chi Nan University - NCNU). Combining *"Mingalar"* (မင်္ဂလာ), the traditional Myanmar greeting of goodwill and blessing, with *"Mate"*, meaning trusted companion, the project delivers:
- **Verified Student Guides:** Higher education admissions, scholarships, ARC residence procedures, legal work permits, and healthcare.
- **Multilingual AI RAG Assistant:** An AI advisor powered by Groq and Supabase pgvector that answers student questions in Burmese, English, and Traditional Chinese with source citations.
- **Community Forum & Campus Events:** Peer-to-peer discussion boards, experience sharing, and campus cultural activity reservations.
- **Full-featured Admin Console:** Complete User Management, Article CMS, PDF knowledge ingestion, and student satisfaction feedback monitoring.

---

## 2. Platform Architecture & Directory Structure

```text
MingalarMate/
├── index.html                      # Main landing page with Auth & AI Assistant integration
├── pages/
│   ├── information-center.html     # Searchable & categorized student guides (6 topics)
│   ├── community-forum.html        # Student Q&A discussion board & peer exchange
│   ├── events.html                 # Campus cultural activities & RSVP reservations
│   ├── study-in-taiwan.html        # Academic pathways, admissions, scholarships
│   ├── living-in-taiwan.html       # ARC, NHI healthcare, SIM, housing, transit
│   ├── part-time-jobs.html         # Ministry of Labor work permits & legal guidelines
│   ├── about.html                  # Project background, implemented platform features
│   └── admin.html                  # Admin Console: Users, Articles, PDF Ingestion, Feedback
├── assets/
│   ├── css/style.css               # Shared Taiwan-inspired responsive design system
│   ├── js/
│   │   ├── main.js                 # Mobile navigation, sidebar drawer, link resolution
│   │   ├── i18n.js                 # Trilingual engine (English, Burmese, Traditional Chinese)
│   │   ├── auth.js                 # Supabase authentication & student profiles
│   │   └── chat.js                 # Floating Multilingual AI RAG Assistant widget
│   └── images/                     # Local SVG illustrations, icons, and logo
└── backend/
    ├── app/
    │   ├── main.py                 # FastAPI application, health checks, & CORS middleware
    │   ├── config.py               # Environment configuration settings
    │   ├── routers/
    │   │   ├── auth.py             # User signup, login, session
    │   │   ├── profiles.py         # Profile & language preference updates
    │   │   ├── articles.py         # Article search, category filter & reading
    │   │   ├── documents.py        # PDF text extraction & pgvector indexing
    │   │   ├── chat.py             # Multilingual AI RAG chat & feedback endpoints
    │   │   ├── admin.py            # Registered students, article CMS, & metrics
    │   │   ├── forum.py            # Community forum posts & comments
    │   │   └── events.py           # Student events & RSVPs
    │   └── services/
    │       ├── supabase_client.py  # Supabase client singleton
    │       ├── embedding_service.py# 768-dim semantic vector embedding generator
    │       ├── pdf_processor.py    # PyMuPDF text extractor & chunker
    │       └── rag_service.py      # Groq LLM inference + pgvector RAG pipeline
    ├── schema.sql                  # Supabase PostgreSQL & pgvector database schema
    ├── seed_articles.sql           # Baseline articles seed script for all 6 categories
    ├── schema_forum_events.sql     # Forum & events schema migration
    ├── requirements.txt            # Python dependencies
    └── .env                        # Local development environment configuration
```

---

## 3. Platform Capabilities & Modules

### 👤 User Management & Student Profiles
- Secure user registration, login, and session persistence via Supabase Auth.
- Student profiles storing full name, university affiliation, and preferred language.
- Admin role enforcement: users with `role: 'admin'` gain access to the Admin Dashboard.

### 📚 Information Center & Article CMS
- 6 core domains: Education & University, Visa & Residence, Part-time Jobs, Accommodation, Transportation, and Daily Life & Health.
- Full search by keywords and filter by topic category.
- Administrative CMS: Create, edit, toggle publishing status (Published / Draft), and delete articles.

### 🤖 Multilingual AI RAG Assistant
- Powered by **Groq** (`openai/gpt-oss-120b`) and **Supabase pgvector**.
- Answers queries in **Burmese** (မြန်မာဘာသာ), **English**, and **Traditional Chinese** (繁體中文).
- Retrieves relevant document chunks and published articles, grounding responses in verified facts.
- Displays verified source citations (e.g. `Article: Student Work Permit Rules & Ministry of Labor Regulations`).
- Prevents duplicate submissions and displays clear loading indicators.
- Resilient dual-mode: attempts FastAPI backend first; if offline, provides direct database article excerpts so students never receive a raw "Failed to fetch" screen.

### 💬 Community Forum & Campus Events
- Student Q&A board categorized by Study, Living, Jobs, and General Discussion.
- Interactive comment threads, upvotes, and peer mentoring.
- Campus cultural events (e.g. Thingyan Water Festival, Orientation, Job Seminars) with seat reservation trackers.

### ⚙️ Administrator Console (`pages/admin.html`)
- **Key Metrics:** Registered students count, published articles count, pgvector chunks, and average satisfaction score.
- **Registered Students Table:** Search by name/email, filter by role (Student / Admin), sort by date, pagination, and one-click role promotion/demotion.
- **Published Articles Table:** Search by title, filter by category/status, sort by date, detail view modal, edit modal, status toggle, and delete with confirmation.
- **PDF Knowledge Base:** Ingest official PDF handbooks using PyMuPDF to extract text and generate 768-dim embeddings into pgvector.
- **Student Feedback:** Review star ratings and written comments to continuously improve answers.

---

## 4. Local Setup & Execution Guide

### Prerequisites
- Python 3.10+ installed
- Modern web browser (Chrome, Edge, Firefox, Safari)

### Step 1: Install Backend Dependencies
```bash
cd backend
python -m pip install -r requirements.txt
```

### Step 2: Configure Environment Variables
Ensure `backend/.env` is configured (or copy from `.env.example`):
```ini
SUPABASE_URL=https://ostgjholyutdafvgwivp.supabase.co
SUPABASE_ANON_KEY=sb_publishable_GgulANKDw-y60IecudKB5A__T-jVw1m
GROQ_API_KEY=your-groq-api-key
ENVIRONMENT=development
FRONTEND_URL=http://localhost:8000,http://127.0.0.1:8000,http://localhost:5500,https://khunthaeoo.github.io
```

### Step 3: Run the FastAPI Backend
```bash
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
You can verify the backend is running at:
- API Health Check: `http://127.0.0.1:8000/health`
- Swagger Interactive Docs: `http://127.0.0.1:8000/docs`

### Step 4: Preview the Website
Open `index.html` in your browser or run a simple local web server:
```bash
# In the project root directory:
python -m http.server 5500
```
Navigate to `http://localhost:5500` or open `index.html` directly.

---

## 5. Deployment Guide

### Frontend Deployment (GitHub Pages)
The frontend is 100% static HTML5, CSS3, and Vanilla JavaScript, designed for direct hosting on **GitHub Pages**:
1. Push your repository to GitHub: `https://github.com/Khunthaeoo/mingalar`
2. In the repository settings, go to **Pages**.
3. Under **Branch**, select `main` (or `master`) and directory `/ (root)`.
4. Click **Save**. The website will be published at `https://khunthaeoo.github.io/mingalar/`.

### Backend Deployment (Production API)
Because GitHub Pages only serves static files, host the FastAPI backend on a free cloud container platform:
- **Render.com:** Create a new Web Service pointing to `backend/`, set environment to Python, and start command to `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- **Railway.app / Fly.io:** Deploy using the provided `requirements.txt` and `backend/app/main.py`.

Once deployed, set the frontend API URL either:
1. In `assets/js/chat.js` or via `window.MINGALARMATE_API_URL = 'https://your-api.onrender.com/api'`.
2. Or click the ⚙️ gear icon in the AI Assistant chat header to enter your production API base URL directly.

---

## 6. Security & Verification Policy

- **No Secrets in Frontend:** The frontend only uses the public Supabase Anon key (`sb_publishable_...`). All sensitive operations (such as Groq API keys and document embedding processing) are kept server-side in the backend environment.
- **Admin Authentication:** Management sections in `pages/admin.html` require a verified administrator account with `role: 'admin'`. Unauthorized users and unauthenticated guests are automatically blocked by the authentication guard.
- **Accurate Information Disclaimer:** MingalarMate provides educational student orientation only. Information does not constitute individualized immigration or legal advice. Students are always directed to verify official rules with the National Immigration Agency (NIA), Ministry of Labor (MOL), and university Offices of International Affairs (OIA).

---

&copy; 2026 MingalarMate. Independent Student Information Project.
