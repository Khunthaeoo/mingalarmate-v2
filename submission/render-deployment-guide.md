# MingalarMate — Render Deployment Guide (Two Separate Services)

**Prepared:** 2026-12-11  
**Status:** Ready for manual deployment once you push your reviewed local changes to GitHub. *(Nothing has been deployed or pushed automatically.)*

---

## 1. Repository & Branch to Connect

- **GitHub Repository:** Your MingalarMate public/private GitHub repository (e.g., `https://github.com/khunthaeoo/MingalarMate` — note: your current local folder `D:\Generative AI\MingalarMate` does not have a `.git` folder initialized yet, so make sure your latest local files are committed/pushed to your GitHub repo's `main` branch before connecting Render, while keeping `backend/.env` excluded via `.gitignore`).
- **Branch:** `main` (or your default branch on GitHub).
- **Optional Blueprint:** A verified [render.yaml](file:///D:/Generative%20AI/MingalarMate/render.yaml) is included at the repository root, or you can create both services manually in the Render Dashboard using the exact values below.

---

## 2. Service A — Backend (Render Web Service: FastAPI)

Deploy the backend **first** so you get its real HTTPS URL before configuring the frontend.

| Render Setting | Exact Value |
| :--- | :--- |
| **Service Type** | Web Service |
| **Runtime** | Python 3 |
| **Root Directory** | `backend` |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| **Health Check Path** | `/health` |

### Required Backend Environment Variables (Enter Manually in Render Dashboard → Environment)

| Key | Required? | Where to Get It / What to Enter |
| :--- | :---: | :--- |
| `SUPABASE_URL` | **Required** | Your existing Supabase Cloud project URL (same value as local `backend/.env`) |
| `SUPABASE_ANON_KEY` | **Required** | Your existing Supabase publishable/anon key (same value as local `backend/.env`) |
| `GROQ_API_KEY` | **Required** | Your Groq Cloud API key for `openai/gpt-oss-120b` (same value as local `backend/.env`) |
| `ENVIRONMENT` | **Required** | `production` |
| `FRONTEND_URL` | **Required** | Comma-separated allowed origins, e.g. `https://<your-render-frontend>.onrender.com,https://khunthaeoo.github.io` |
| `GOOGLE_API_KEY` | *Optional* | Leave unset to keep the current 768-dim local fallback embedding mode; only add if you decide to switch to Google Gemini `models/text-embedding-004` (and re-upload any existing PDFs) |
| `SUPABASE_SERVICE_ROLE_KEY` | *Not Required* | Leave unset — the backend uses JWT forwarding (`get_supabase_for_user`) + Supabase RLS |

> **Security Reminder:** Never commit `backend/.env`, never expose `GROQ_API_KEY` or service-role keys in frontend JavaScript, and never disable Supabase RLS.

---

## 3. Service B — Frontend (Render Static Site)

| Render Setting | Exact Value |
| :--- | :--- |
| **Service Type** | Static Site |
| **Root Directory** | *(leave blank / `.`)* |
| **Build Command** | *(leave blank — zero build step)* |
| **Publish Directory** | `.` |

This publishes `index.html`, all 9 pages in `pages/`, `assets/` (`css/`, `js/`, `images/`), and `locales/` (`en.json`, `zh-TW.json`, `my.json`) with all relative links intact.

---

## 4. Connecting Frontend to Your Deployed Render Backend

1. After Service A (FastAPI) finishes deploying, copy its real Render URL (for example: `https://mingalarmate-api.onrender.com`).
2. Open [assets/js/main.js](file:///D:/Generative%20AI/MingalarMate/assets/js/main.js#L13) and paste that URL with `/api` at the end into `PRODUCTION_API_BASE_URL`:
   ```javascript
   const PRODUCTION_API_BASE_URL = 'https://<your-real-render-backend>.onrender.com/api';
   ```
3. Commit and push that 1-line update to GitHub so Render Static Site redeploys automatically.
   - Local development (`localhost` / `127.0.0.1`) automatically continues using `http://127.0.0.1:8000/api`.
   - Production (Render Static Site or GitHub Pages) automatically uses `PRODUCTION_API_BASE_URL` and **never** calls `127.0.0.1`.
4. Go back to Service A (Backend) → **Environment** → update `FRONTEND_URL` to include your exact Render Static Site domain (`https://<your-render-frontend>.onrender.com`) and save/redeploy.

---

## 5. Testing the Deployed Services

Once both Render services show **Live**:

1. **Test Backend Health Endpoint:**
   - Open `https://<your-render-backend>.onrender.com/health` → expect `{"status": "healthy", "environment": "production"}`.
   - Open `https://<your-render-backend>.onrender.com/` → expect `"status": "online"` and `"llm_engine": "Groq openai/gpt-oss-120b"`.
2. **Test Protected Admin Metrics:**
   - Open `https://<your-render-backend>.onrender.com/api/admin/metrics` without a token → expect HTTP `401`.
3. **Test Deployed AI Assistant & RAG:**
   - Open your Render Static Site URL → click **Ask AI Mate** → ask a question in English, Traditional Chinese, or Burmese → confirm a complete answer with **Verified Official Sources** returns without CORS or network errors.
4. **Test Core Pages:**
   - Verify all 10 pages, UI language switching (`English` / `繁體中文` / `မြန်မာ`), Login/Register, Forum, Events, Profile, Footer Contact Email (`s113321056@mail1.ncnu.edu.tw`), and Admin Console.

> **Free-Tier Cold Start Note:** On Render's free Web Service tier, the FastAPI backend sleeps after ~15 minutes of inactivity and may take 30–50 seconds to wake up on the first request. Open `/health` right before your live professor demonstration or video recording so it is warm!
