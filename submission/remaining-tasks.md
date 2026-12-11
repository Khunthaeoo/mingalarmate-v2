# MingalarMate — Remaining Tasks Before Final Submission & Deployment

**Updated:** 2026-12-11

---

## A. Completed Approved Fixes
- [x] Protected `GET /api/admin/metrics` with `verify_admin(authorization)` (401/403/200 verified).
- [x] Increased `max_tokens` (`1024` → `1800`) and retrieved article context (`[:1200]`) in `rag_service.py` (EN/zh-TW/my verified complete with zero truncation).
- [x] Replaced placeholder contact email with `s113321056@mail1.ncnu.edu.tw` in `assets/js/main.js`.
- [x] Centralized local (`http://127.0.0.1:8000/api`) vs. production (`PRODUCTION_API_BASE_URL`) API URL configuration across `main.js`, `chat.js`, and all 5 interactive pages.
- [x] Created `render.yaml` and `submission/render-deployment-guide.md`.

---

## B. Manual Actions Needed From You

1. **Upload at Least 1 Sample Official PDF & Test PDF RAG:**
   - Sign in as Admin at `http://127.0.0.1:5500/pages/admin.html` → **PDF Knowledge Base (RAG)** → upload a sample PDF → ask the AI Assistant a question from that PDF and verify page citations.
2. **Manual Browser Verification:**
   - Confirm signed-in Admin loads `GET /api/admin/metrics` cleanly in `pages/admin.html`, and an ordinary Student account cannot access Admin metrics/tabs.
   - Confirm Student Profile editing, Avatar upload (`avatars` Storage bucket), Privacy toggles, Forum, Events, and Footer Contact Email (`s113321056@mail1.ncnu.edu.tw`).
3. **Push Reviewed Code to GitHub (When You Approve):**
   - Initialize/sync Git with your GitHub repository (`main` branch), ensuring `backend/.env` is NOT committed (protected by `.gitignore`).
4. **Deploy on Render (Follow `submission/render-deployment-guide.md`):**
   - Deploy Backend Web Service (`rootDir: backend`) with manual environment variables (`SUPABASE_URL`, `SUPABASE_ANON_KEY`, `GROQ_API_KEY`, `ENVIRONMENT=production`, `FRONTEND_URL`).
   - Copy the real Render backend HTTPS URL into `PRODUCTION_API_BASE_URL` in `assets/js/main.js` and push.
   - Deploy Frontend Static Site (`publishDirectory: .`) and update backend `FRONTEND_URL` with the Render frontend domain.
5. **Final Submission Package (Phase 6 — `final-report.pdf`):**
   - Save your 10 real screenshots in `submission/evidence/` (per `submission/screenshot-checklist.md`).
   - Record & upload your < 3-minute YouTube Demo Video (per `submission/demo-script.md`) and share the URL so I can add it to `index.html` and generate `submission/final-report.pdf`.
   - Provide cover page details (course name, your name & student ID, professor's name, GitHub URL).
