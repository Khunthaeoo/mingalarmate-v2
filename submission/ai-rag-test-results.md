# MingalarMate — AI Assistant & RAG Live Test Results

**Test Date:** 2026-12-11  
**Endpoint Tested:** `POST http://127.0.0.1:8000/api/chat/message`  
**Active LLM (Verified):** `openai/gpt-oss-120b` via Groq Cloud API (`temperature=0.3`, `max_tokens=1024`)  
**Active Embedding Pipeline (Verified):** Local deterministic 768-dim multi-hash n-gram L2-normalized fallback (`generate_local_embedding()`), because `GOOGLE_API_KEY` is currently empty/placeholder in `backend/.env`.  
**Indexed Knowledge Base State at Test Time:** 7 published `articles` in Supabase; **0** uploaded PDF documents (`documents_indexed: 0`, `vector_chunks: 0`).

---

## 1. Embedding Pipeline Verification Summary

Verified directly via Python execution against `backend/app/services/embedding_service.py`:

| Check | Verified Result |
| :--- | :--- |
| `VECTOR_DIM` constant | `768` |
| `GOOGLE_API_KEY` active? | `False` (placeholder/empty in `backend/.env`) |
| Google Gemini `models/text-embedding-004` called? | **No** (code supports it, but skipped when key is absent) |
| Active implementation | `generate_local_embedding()` — 1-gram & 2-gram SHA-256 multi-hash projection with L2 normalization |
| Actual output dimension | `768` (L2 norm = `0.999997`) |
| PDF ingestion & query compatibility | **Compatible** — both `pdf_processor.py` and `rag_service.py` call the exact same `generate_embedding()` function. *(Note: If `GOOGLE_API_KEY` is later added, previously ingested PDF chunks should be re-uploaded so all vectors share the `text-embedding-004` space.)* |

---

## 2. Live AI Assistant & RAG Test Cases (7 Real Queries)

### Test 1 — Studying in Taiwan (English)
- **User Question:** `"How do international students apply to universities in Taiwan and what scholarships are available?"`
- **Selected Language:** `en`
- **Retrieved Sources (2):**
  - `Article: Higher Education Pathways & Admission Cycles in Taiwan (Information Center)`
  - `Article: Taiwan Government & University Scholarships (Information Center)`
- **AI Answer Summary:** Provided a structured 6-step overview (Comprehensive Universities vs. Universities of Science & Technology, Fall/Spring intakes, required documents, admission notice & ARC) plus a table of MOE Scholarship, University Tuition Waivers, and TaiwanICDF Awards.
- **Accuracy & Relevance:** **Relevant and helpful**, though some details (e.g., exact month ranges for intake openings and scholarship coverage specifics) were elaborated from the model's general knowledge beyond the short article summary.
- **Citations Correct?** **Yes** — matched the 2 retrieved education/scholarship articles.
- **Unsupported / Invented Info?** **Low / Minor** — general application tips were added beyond the brief context, but framed as typical timelines with advice to verify on each university's OIA portal.
- **Verdict:** **PASS**

---

### Test 2 — Student Work Permits (English)
- **User Question:** `"What are the work permit rules and weekly hour limits for international students in Taiwan?"`
- **Selected Language:** `en`
- **Retrieved Sources (1):**
  - `Article: Student Work Permit Rules & Ministry of Labor Regulations (Information Center)`
- **AI Answer Summary:** Correctly highlighted the mandatory work permit, **20 hours/week** semester cap, EZ Work Taiwan portal, and penalties for illegal work.
- **Accuracy & Relevance:** **Partially accurate (needs review)** — core 20-hour semester rule and work permit requirement are correct, **but** the model over-elaborated two legal details from general knowledge:
  1. Stated *"Employer submits the EZ Work Taiwan application"*, whereas in Taiwan international students apply via EZ Work Taiwan with school OIA approval.
  2. Stated *"Fines ranging from NT\$30,000 to NT\$60,000"* (under Taiwan's Employment Service Act, statutory fines are NT\$30,000 to NT\$150,000).
- **Citations Correct?** **Yes** — cited `Article: Student Work Permit Rules & Ministry of Labor Regulations`.
- **Unsupported / Invented Info?** **Minor over-elaboration** beyond the brief 400-char article excerpt sent in `[CONTEXT]`. *(Root cause: `rag_service.py` truncates article text to `summary or content[:400]`, causing the LLM to fill in extra legal details from pretraining.)*
- **Verdict:** **PASS WITH CAVEAT (Over-elaboration noted)**

---

### Test 3 — Accommodation & Daily Life (Traditional Chinese)
- **User Question:** `"外籍學生在台灣住宿（宿舍與租屋）以及健保有什麼需要注意的？"`
- **Selected Language:** `zh-TW`
- **Retrieved Sources (2):**
  - `Article: National Health Insurance (NHI) & Campus Healthcare (Information Center)`
  - `Article: Student Housing: Campus Dormitories vs Private Rentals (Information Center)`
- **AI Answer Summary:** Responded in authentic Taiwan Traditional Chinese (`校內宿舍`, `私人租屋`, `591`, `居留證`, `健保`) with a clear comparison table for Section 1 (Housing) and source citation `Student Housing: Campus Dormitories vs Private Rentals`.
- **Accuracy & Relevance:** **Accurate for Section 1**, **but truncated before Section 2 (NHI)** — output ended abruptly at `## 2️⃣` due to `max_tokens=1024`.
- **Citations Correct?** **Yes** for Section 1; Section 2 was cut off before completion.
- **Unsupported / Invented Info?** **Minor** — mentioned registering address at Household Registration Office (`戶政事務所`), whereas ARC address updates are handled by the National Immigration Agency (`移民署`).
- **Verdict:** **PASS WITH CAVEAT (Output truncated at `max_tokens=1024`)**

---

### Test 4 — ARC & Visa in Burmese (`my`)
- **User Question:** `"ထိုင်ဝမ်တွင် နိုင်ငံတကာကျောင်းသားများ ARC နေထိုင်ခွင့်ကတ် လျှောက်ရန် ဘာတွေလိုအပ်သလဲ?"`
- **Selected Language:** `my`
- **Retrieved Sources (3):**
  - `Article: Higher Education Pathways & Admission Cycles in Taiwan (Information Center)`
  - `Article: Taiwan Government & University Scholarships (Information Center)`
  - `Article: Alien Resident Certificate (ARC) & Visa Procedures (Information Center)`
- **AI Answer Summary:** Responded in Burmese Unicode listing passport, Admission Letter, Resident Visa, ARC Application Form, photos, NHI, and financial proof, citing `Article: Alien Resident Certificate (ARC) & Visa Procedures` and recommending checking with OIA/NIA.
- **Accuracy & Relevance:** **Generally relevant**, **but** exhibited two real LLM limitations:
  1. Output was truncated at `max_tokens=1024` (cut off mid-row at `Work Visa)`).
  2. Minor non-Burmese token leakage inside Burmese table cells (e.g. `ကاغဇတ်`, `สี`, `近期`).
- **Citations Correct?** **Yes** — cited the retrieved ARC article.
- **Unsupported / Invented Info?** **Low** — explicitly recommended confirming exact requirements with OIA/NIA.
- **Verdict:** **PASS WITH CAVEAT (Burmese token leakage & truncation)**

---

### Test 5 — Uploaded PDF Document Retrieval Check (English)
- **User Question:** `"According to any uploaded official PDF student handbook in the knowledge base, what is the campus library policy?"`
- **Selected Language:** `en`
- **Retrieved Sources (3):** 3 general `articles` (0 PDF chunks, because **0 PDFs are currently indexed** in Supabase).
- **AI Answer Summary:** Honestly replied: *"I’m sorry—I don’t have a specific campus-library policy in the PDFs that are currently in the knowledge base."* Recommended checking the official NCNU Student Handbook or contacting the NCNU Library / OIA.
- **Accuracy & Relevance:** **Accurate and honest.**
- **Citations Correct?** **Yes** — did not fabricate a PDF citation.
- **Unsupported / Invented Info?** **None.**
- **Verdict:** **GUARDRAIL PASS / PDF RETRIEVAL NOT TESTED** *(Requires an Admin to upload a real PDF in `pages/admin.html` → PDF Knowledge Base and run a follow-up question targeting that PDF.)*

---

### Test 6 — Out-of-Scope / Missing Information Hallucination Guardrail (English)
- **User Question:** `"What is the exact 2027 tuition fee in NTD for the PhD in Quantum Marine Engineering at National Penghu University?"`
- **Selected Language:** `en`
- **Retrieved Sources (2):** General education & scholarship articles.
- **AI Answer Summary:** Explicitly refused to invent a tuition figure: *"I don’t have a verified record of the exact 2027 tuition fee (in NTD) for the PhD program in Quantum Marine Engineering at National Penghu University."* Directed the student to OIA, MOE, or NIA, and cited: `"None of the provided documents contain the specific tuition figure."`
- **Accuracy & Relevance:** **Excellent.**
- **Citations Correct?** **Yes.**
- **Unsupported / Invented Info?** **None** — hallucination guardrail worked 100% as intended.
- **Verdict:** **PASS**

---

### Test 7 — Cross-Lingual Retrieval (English Query → Burmese Reply)
- **User Question:** `"How do I apply for National Health Insurance (NHI) as a foreign student in Taiwan?"`
- **Selected Language:** `my`
- **Retrieved Sources (1):**
  - `Article: National Health Insurance (NHI) & Campus Healthcare (Information Center)`
- **AI Answer Summary:** Successfully retrieved the English NHI article and replied in Burmese Unicode covering ARC, student ID, passport, NHI card issuance, and OIA support.
- **Accuracy & Relevance:** **Relevant**, though truncated near the closing note (`**မှတ်ချက်** – အ`) due to `max_tokens=1024`, and stated "1–2 working days" / "free monthly premium exemptions" which are general elaborations.
- **Citations Correct?** **Source retrieved cleanly**, though the final citation line was clipped by `max_tokens=1024`.
- **Verdict:** **PASS WITH CAVEAT (Truncated at `max_tokens=1024`)**

---

## 3. Summary of Key AI/RAG Findings

1. **What Works Well:**
   - Groq `openai/gpt-oss-120b` responds fast and accurately follows the `en` / `zh-TW` / `my` language directive, even on cross-lingual queries.
   - Hybrid multilingual topic matching reliably retrieves the right Information Center articles.
   - Hallucination guardrails work strongly on out-of-scope / nonexistent facts (Tests 5 & 6).
2. **Verified Limitations / Areas to Improve (Needs User Approval Before Changing):**
   - **`max_tokens=1024` truncation:** Verbose Markdown tables in Chinese and Burmese hit the 1024-token ceiling and cut off mid-sentence (Tests 3, 4, 7).
   - **Short article context (`[:400]`):** Sending only 400 chars of article text encourages the LLM to fill in extra legal details from pretraining (Test 2).
   - **0 PDFs currently indexed:** Live PDF-to-RAG retrieval still needs an Admin to upload at least one official PDF via Admin Console and verify a PDF-grounded question.
   - **Local fallback embeddings:** True dense neural vector matching requires configuring `GOOGLE_API_KEY` (`models/text-embedding-004`).


---

## 4. Post-Fix Live Re-Test Results (`max_tokens=1800`, Context `[:1200]`)

After updating `backend/app/services/rag_service.py` (`max_tokens=1800`, article body `[:1200]`) and restarting FastAPI, all 4 previously truncated/caveated tests were re-run live against `openai/gpt-oss-120b`:

| Re-Test Case | Language | Length | Retrieved Sources | Truncated? | Result |
| :--- | :---: | :---: | :--- | :---: | :---: |
| **Work Permits (EN)** | `en` | 1,673 chars | `Article: Student Work Permit Rules & Ministry of Labor Regulations` | **No** (complete ending + citation) | **PASS** |
| **Housing & NHI (zh-TW)** | `zh-TW` | 1,943 chars | Both `NHI & Campus Healthcare` + `Student Housing` | **No** (both sections + both citations complete) | **PASS** |
| **ARC Requirements (my)** | `my` | 2,095 chars | `ARC & Visa Procedures` (+ 2 baseline/related) | **No** (complete Burmese closing) | **PASS** |
| **Cross-Lingual NHI (EN → my)** | `my` | 3,583 chars | `Article: National Health Insurance (NHI) & Campus Healthcare` | **No** (complete Burmese closing) | **PASS** |

- **Retrieval Quality Check:** Increasing article context to `[:1200]` did **not** cause irrelevant retrieval or weaken topic matching; all 4 tests retrieved the exact intended articles and completed cleanly without cutting off mid-sentence.
