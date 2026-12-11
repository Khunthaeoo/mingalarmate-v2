# MingalarMate 期末專題報告（草稿）

> **課程名稱：** [請填寫課程名稱，例如：生成式 AI 應用與實作]  
> **專案名稱：** MingalarMate — 在台緬甸籍與國際學生多元資訊與 AI 輔助平台  
> **組員 / 學生姓名：** [請填寫姓名與學號]  
> **指導教授：** [請填寫教授姓名]  
> **日期：** 2026 年 12 月  
> **GitHub 專案網址：** [請確認並填入公開 Repository URL，例如：https://github.com/khunthaeoo/MingalarMate]  
> **展示網站網址：** [請填入 GitHub Pages 或本機展示說明]  
> **3 分鐘 Demo 影片（YouTube）：** `[尚未填入 — 請於錄製上傳後提供實際 YouTube 網址]`

---

## 1. 專案介紹

### 1.1 專案名稱與理念
**MingalarMate** 結合了緬甸語傳統問候語 **「Mingalarba（မင်္ဂလာပါ）」**（意為祝福與友善問候）以及英語 **「Mate」**（夥伴），象徵陪伴初到台灣的緬甸籍與國際學生度過學業、生活與文化適應期的可靠夥伴。本專案屬於**獨立的學生資訊與社群平台**，並非政府機關、大學或移民署官方網站。

### 1.2 專案背景與目標使用者
- **目標使用者：** 計畫來台留學、剛抵達台灣，或正在台灣就讀（初期以國立暨南國際大學 NCNU 與周邊國際學生情境為出發點）的**緬甸籍學生與各國國際學生**。
- **欲解決的痛點：**
  1. **資訊分散且跨語言門檻高：** 留學申請、外僑居留證（ARC）、全民健康保險（NHI）、勞動部學生工作許可（Work Permit）等規範分散在不同官方網站，且多數為繁體中文或法律專有名詞，新生難以快速理解。
  2. **容易誤觸法規紅線：** 許多外籍生不清楚學期間每週 20 小時工時上限與「未領工作證不可打工」的強制規範。
  3. **缺乏同儕交流與活動整合空間：** 學生需要一個結合實用指南、即時 AI 檢索問答、社群論壇討論與校園活動報名的整合入口。

### 1.3 專案主要目標
1. 建立乾淨、響應式（RWD）、適合桌面與手機瀏覽的學生資訊入口網站。
2. 導入結合 **RAG（Retrieval-Augmented Generation，檢索增強生成）** 的多語言 AI 學生助理，回答問題時優先引用站內文章與上傳之官方 PDF 文件來源，降低 AI 幻覺（Hallucination）。
3. 提供實際運作的資料庫後端功能：學生帳號註冊/登入、個人檔案與活動紀錄、社群論壇（含巢狀回覆與熱門貼文排行）、校園活動建立與報名管理（含台灣時間截止日與名額限制），以及具備角色權限控管（RLS）的管理者後台。

---

## 2. 使用的 AI 模型與技術

本專案明確區分**大型語言模型（LLM）**、**向量嵌入模型（Embedding Pipeline）**、**PDF 文件處理工具**與**向量資料庫**，以下皆依據專案實際程式碼與設定檔（`backend/app/services/`）整理：

### 2.1 大型語言模型（LLM）：`openai/gpt-oss-120b`（透過 Groq Cloud API）
- **模型名稱與來源：** `openai/gpt-oss-120b`，透過 Groq Cloud Chat Completions API（`https://api.groq.com/openai/v1/chat/completions`）呼叫。
- **實際使用位置：** `backend/app/services/rag_service.py`（`GROQ_MODEL = "openai/gpt-oss-120b"`，`temperature = 0.3`，`max_tokens = 1024`）。
- **功能與選用原因：**
  - 負責根據 RAG 檢索出的 `[CONTEXT]` 文件內容與對話歷史，生成友善、有條理且附帶來源引註（Source Citations）的回答。
  - 支援 **English**、**繁體中文（台灣慣用語）** 與 **緬甸語 Unicode（မြန်မာဘာသာ）** 多語言生成，且在 Groq 推論平台上回應速度極快，適合即時互動的學生問答情境。
  - 搭配系統提示詞（System Prompt）防幻覺規範：若檢索上下文缺乏驗證資料，不可編造法規、費用或截止日期，須建議學生向學校國際事務處（OIA）或台灣官方機構（移民署 NIA、勞動部 MOL、教育部 MOE）查證。
- **實際輸入與輸出範例（本機實測紀錄）：**
  - *輸入問題（英文）：* `"How many hours per week can international students work part-time in Taiwan?"`
  - *設定語言 `zh-TW` 實際輸出節錄：* 「根據台灣勞動部的相關規定，國際學生在學期中每週最多可從事 **20 小時** 的兼職工作…… **來源**：Article: Student Work Permit Rules & Ministry of Labor Regulations」
  - *設定語言 `my` 實際輸出節錄：* 「အပြည်ပြည်ဆိုင်ရာကျောင်းသားများသည် တိုင်ဝမ်တွင် အစီအစဉ်အရ တစ်ပတ်လျှင် **အများဆုံး ၂၀ နာရီ** အထိ အပိုအလုပ် (part-time) လုပ်နိုင်ပါသည်။……」

> *誠實稽核註記：`backend/app/main.py` 根路徑 `GET /` 回傳的靜態描述字串仍殘留舊版 `"llm_engine": "Groq Llama 3.3"`，實際推論引擎以 `rag_service.py` 呼叫之 `openai/gpt-oss-120b` 為準。*

### 2.2 向量嵌入機制（768 維 Embedding Pipeline）
- **實作位置：** `backend/app/services/embedding_service.py`（`VECTOR_DIM = 768`）。
- **雙層架構設計（誠實說明程式支援與目前本機執行狀態）：**
  1. **雲端神經網路嵌入模型（程式支援）：** Google Gemini **`models/text-embedding-004`**（透過 `generativelanguage.googleapis.com` 產生 768 維語意向量），當環境變數 `GOOGLE_API_KEY` 設定完成時自動啟用。
  2. **本機確定性 768 維備援向量產生器（目前本機 `.env` 實際啟用）：** 由於目前本機環境未設定 `GOOGLE_API_KEY`，系統會自動切換至內建的 `generate_local_embedding()`，透過 1-gram / 2-gram 多重 SHA-256 雜湊投影與 L2 正規化產生 768 維向量。此設計確保在無 Google API 金鑰的開發環境下，PDF 入庫與 Supabase `pgvector` 相似度查詢仍可正常運作，但在跨語言與同義詞語意比對精準度上不如 `text-embedding-004`，因此搭配了 `rag_service.py` 的多語言主題關鍵字檢索作為補強。

### 2.3 PDF 文字擷取與 RAG 檢索技術
- **PDF 解析函式庫：** **PyMuPDF**（`pymupdf` / `fitz`，`>=1.24.0`，位於 `backend/app/services/pdf_processor.py`），負責逐頁擷取管理者上傳之官方 PDF 文字，並依段落切分為每塊小於 600 字元的文字區塊（Chunks），附上 `file_name` 與 `page` 中繼資料。
- **向量資料庫與混合式檢索：** **Supabase PostgreSQL + `pgvector` 擴充套件**。查詢時先呼叫 Supabase RPC `match_document_chunks`（`match_threshold = 0.35`，`match_count = 4`），再結合站內 `articles` 資料表之六大主題多語言關鍵字比對（支援英文、緬甸文、繁體中文），最後將檢索結果送入 LLM 生成附來源引註的回覆。

### 2.4 開發輔助 AI 工具
- **Antigravity（AI 代理開發環境）：** 搭配專案根目錄的 `AGENTS.md` 開發規範文件，協助進行前端頁面建置、FastAPI 路由實作、SQL Migration 與 RLS 權限設計、除錯與程式碼檢查。

---

## 3. 系統架構與主要功能

### 3.1 整體系統架構
- **前端（Frontend）：** 純語意化 **HTML5 + CSS3 + Vanilla JavaScript**（無前端框架與建置工具，相容 GitHub Pages 靜態部署），共 10 個網頁、1 份共用樣式表（`assets/css/style.css`）、4 個共用模組（`i18n.js`、`main.js`、`auth.js`、`chat.js`）及 3 份介面語系檔（`locales/en.json`、`zh-TW.json`、`my.json`）。
- **後端（Backend）：** **Python FastAPI + Uvicorn**（`backend/app/main.py`），包含 9 個 API Router、共 47 支 REST API 端點，負責認證驗證、資料存取、PDF 向量入庫與 AI RAG 推論。
- **雲端資料庫、認證與儲存（Supabase Cloud）：** 使用 PostgreSQL 儲存使用者資料、文章、論壇、活動、意見回饋與 PDF 向量區塊，搭配 **Supabase Auth（JWT）**、**Supabase Storage（`avatars` 儲存桶）** 與 **Row Level Security（RLS）** 確保資料存取安全。

### 3.2 已實作主要功能清單

| 功能模組 | 對應頁面 / 檔案 | 實際完成狀態與說明 |
| :--- | :--- | :--- |
| **靜態學生指南五核心頁** | `index.html`, `study-in-taiwan.html`, `living-in-taiwan.html`, `part-time-jobs.html`, `about.html` | **已完成**。涵蓋留學升學、在台生活（ARC/NHI/交通/住宿）、合法工讀規範與專案介紹。 |
| **精簡導覽列與角色側邊欄** | `assets/js/main.js`, `style.css` | **已完成**。頂部僅保留 5 個核心入口（Home, Study, Living, Jobs, About）；側邊欄依訪客／學生／管理員角色顯示對應功能。 |
| **介面多語言切換（UI-Only）** | `assets/js/i18n.js`, `locales/*.json` | **已完成**。支援 English（預設）、繁體中文、မြန်မာ 介面標籤切換與 `localStorage`／個人檔案持久化；正文與使用者貼文維持原文。 |
| **會員註冊與登入** | `assets/js/auth.js`, `routers/auth.py` | **已完成（本機運作）**。串接 Supabase Auth，提供登入／註冊彈窗與 JWT 驗證。 |
| **資訊中心（Information Center）** | `pages/information-center.html`, `routers/articles.py` | **已完成（本機運作）**。支援關鍵字搜尋與六大分類篩選站內文章。 |
| **AI 智慧助理與 RAG 檢索** | `assets/js/chat.js`, `routers/chat.py`, `rag_service.py` | **已完成（本機運作）**。全站右下角浮動視窗，支援三語回答、推薦問題按鈕、官方來源引註與評分回饋。 |
| **學生交流論壇（Community Forum）** | `pages/community-forum.html`, `routers/forum.py` | **已完成（本機運作）**。訪客可瀏覽公開貼文與所有留言／巢狀回覆；登入學生可發文、留言、回覆、按讚（每人每篇限一次）；提供「熱門貼文」區塊與最新／最受歡迎排序。 |
| **校園與文化活動（Campus Events）** | `pages/events.html`, `routers/events.py` | **已完成（本機運作）**。使用台灣時間（Asia/Taipei）日期時間選擇器，自動驗證截止日與人數上限，支援報名／取消報名，主辦人與管理員可檢視報名名單、搜尋篩選並匯出 CSV。 |
| **管理者後台（Admin Console）** | `pages/admin.html`, `routers/admin.py`, `routers/documents.py` | **已完成（本機運作）**。僅限 `role='admin'` 進入，整合 5 大分頁：註冊學生管理（含檢視學生個人活動）、完整活動歷史管理、文章管理、PDF RAG 知識庫上傳與刪除、意見回饋管理。 |
| **頁尾聯絡我們與意見回饋** | `assets/js/main.js`, `routers/feedback.py` | **已完成（本機運作）**。共用頁尾提供聯絡信箱與回饋表單，寫入 Supabase `site_feedback` 資料表。 |
| **學生個人檔案與我的活動** | `pages/profile.html`, `routers/profiles.py` | **程式碼已完成（需確認 Migration 006 已執行）**。支援編輯個人簡介、上傳/移除大頭貼，以及 4 分頁個人活動紀錄（發文、留言、主辦活動、報名活動）。 |
| **首頁 Demo 影片連結** | `index.html` | **待補上**。將於錄製完成 3 分鐘 YouTube 影片後補上連結。 |

---

## 4. 開發過程與 AI 引導紀錄

本專案在開發過程中遵循「**先架構規範（`AGENTS.md`）→ 先檢查現有資料庫與程式碼 → 小步實作與驗證**」的原則，以下記錄數次關鍵的 AI 協作與修正案例：

### 4.1 透過 `AGENTS.md` 建立專案邊界與準確性原則
- 在專案初期即建立 [AGENTS.md](file:///D:/Generative%20AI/MingalarMate/AGENTS.md)，明確規範：不杜撰台灣法規/費用/截止日、不引入過重的前端框架、保持靜態相對路徑相容 GitHub Pages、不暴露金鑰或服務端憑證，並要求 AI 每次改動前先檢視現有結構。

### 4.2 實際遇到的關鍵問題與 AI 引導修正紀錄

1. **問題一：管理者上傳 PDF 至 RAG 知識庫時發生 Supabase RLS 權限錯誤（`code: 42501`）**
   - *現象：* 在 Admin Console 上傳官方 PDF 時回傳 `new row violates row-level security policy for table "documents"`。
   - *引導與排查：* 要求 AI 不可關閉 RLS 或使用寬鬆的 `WITH CHECK (true)`，而是檢查 JWT 傳遞流程。結果發現後端 `documents.py` 僅使用匿名 Supabase Client（未轉發管理員的 Bearer JWT），導致資料庫 `is_admin()` 判定失敗。
   - *解法：* 實作 `verify_admin_user()` 驗證 JWT 與 `profiles.role = 'admin'`，並改用 `get_supabase_for_user(token)` 帶入管理員憑證寫入 `documents` 與 `document_chunks`，在不削弱 RLS 安全性的前提下解決問題。

2. **問題二：訪客在頁尾送出意見回饋時遇到 `POST /api/feedback` RLS 錯誤**
   - *現象：* 未登入訪客送出回饋時失敗。
   - *排查與解法：* 檢查發現 PostgREST 預設在 `INSERT` 後執行 `SELECT`（`return=representation`），但 `site_feedback` 的 `SELECT` RLS 僅開放給管理員讀取（以保護隱私）。將後端寫入改為 `returning="minimal"` 後，訪客即可安全送出回饋且無法讀取他人資料。

3. **問題三：社群論壇留言不可見與重複按讚問題**
   - *現象：* 早期版本無法顯示其他人的留言與多層回覆，且按讚未綁定個別使用者。
   - *解法：* 新增 Migration `004`，建立 `parent_comment_id` 支援巢狀回覆與 `forum_post_likes` 唯一約束（Unique Constraint）及觸發器同步按讚數，並補上熱門貼文區塊與排序功能。

4. **問題四：導覽列過度擁擠與多語言全頁翻譯不穩定**
   - *調整過程：*
     - **導覽重設計：** 原本頂部導覽列塞入過多項目，經指示重構為僅保留 5 個主要頁面（Home / Study / Living / Jobs / About），將論壇、活動、個人檔案與管理員功能移入具備角色權限控管的側邊欄。
     - **多語言策略簡化：** 全頁長文自動翻譯容易產生不一致與法規誤譯，因此明確指示 AI 簡化為「**僅翻譯介面元素（UI-Only）**」，以英文為主語、繁體中文與緬甸文為介面副語，並保留站內正文與資料庫使用者貼文原貌，同時為 AI 助理後端補上語言指令，讓 AI 依所選語言回答問題。

5. **問題五：移除 Admin Console 介面上的敏感 SQL 設定說明**
   - *調整：* 為避免後台畫面暴露 `UPDATE public.profiles SET role = 'admin'` 範例指令，明確要求移除該 UI 區塊，同時保留既有資料庫管理員權限不變。

> **[請同學補上：個人開發過程截圖與 Prompt 紀錄]**  
> - `[Screenshot Placeholder: evidence/dev-01-antigravity-prompt.png]` — Antigravity 協作對話或程式碼修改畫面  
> - `[請補充 2–3 句你實際檢視並修正 AI 輸出結果的親身經驗]`

---

## 5. 專案測試與實際操作

詳細測項紀錄請參閱 [testing-report.md](file:///D:/Generative%20AI/MingalarMate/submission/testing-report.md)。以下為目前已驗證與待人工補測項目摘要：

| 測試類別 | 測試項目摘要 | 實際結果 |
| :--- | :--- | :--- |
| **前端頁面與語系檔** | 10 個 HTML 頁面與 3 份 `/locales/*.json`（145 keys）HTTP 200 載入、JS 語法檢查、0 缺漏翻譯鍵 | **Passed（已自動化驗證）** |
| **AI 助理與 RAG 三語問答** | 以同一英文問題測試 `POST /api/chat/message` 分別傳入 `en`、`zh-TW`、`my` | **Passed（已實測成功，皆附帶來源引註）** |
| **論壇與活動後端 API** | 公開讀取 `/api/forum/posts`、`/api/events/`、`/api/feedback`（訪客回饋寫入 Supabase） | **Passed（已實測成功）** |
| **PDF 入庫權限控管** | 未登入（401）、一般學生（403）遭攔截；管理員 JWT 轉發通過 RLS 並寫入向量區塊 | **Passed（後端驗證通過）** |
| **瀏覽器互動與 RWD 實測** | 註冊/登入、個人檔案大頭貼上傳（需確認 Migration 006）、論壇發文/回覆/按讚、活動報名/CSV 匯出、手機版側邊欄 | **Pending Manual Check（請依測試清單於瀏覽器實測並截圖）** |

---

## 6. 專案最終成果

目前 MingalarMate 已完成一個整合**資訊導覽、多語言 RAG AI 助理、社群交流、校園活動報名、個人檔案與管理員後台**的完整本機全端雛形，能具體協助緬甸籍與國際學生：
- 快速查找來台留學、ARC、健保與合法工讀（20 小時上限）的官方資源入口。
- 透過右下角 AI 助理以英文、台灣繁體中文或緬甸語發問，取得附帶來源引註的即時解答。
- 在社群論壇發問與交流、報名校園文化與法規講座，並讓活動主辦人即時追蹤與匯出報名名單。

> **[請同學放入實際運作截圖，對應 `submission/screenshot-checklist.md`]**  
> 1. `[Screenshot: evidence/01-homepage.png]` — 首頁與精簡五項導覽列、語言切換器  
> 2. `[Screenshot: evidence/02-login-profile.png]` — 登入畫面與學生個人檔案 / 我的活動  
> 3. `[Screenshot: evidence/03-info-center.png]` — 資訊中心搜尋與分類篩選  
> 4. `[Screenshot: evidence/04-ai-assistant.png]` — AI 助理多語言問答介面  
> 5. `[Screenshot: evidence/05-rag-citations.png]` — RAG 回答與來源引註（Source Citations）  
> 6. `[Screenshot: evidence/06-admin-pdf-rag.png]` — 管理者 PDF 知識庫上傳與區塊紀錄  
> 7. `[Screenshot: evidence/07-community-forum.png]` — 社群論壇熱門貼文與巢狀留言  
> 8. `[Screenshot: evidence/08-campus-events.png]` — 校園活動列表、台灣時間與報名管理  
> 9. `[Screenshot: evidence/09-admin-dashboard.png]` — 管理者後台總覽與活動/使用者管理  

---

## 7. 開發心得與反思

### 7.1 開發過程遇到的最大挑戰與解決方式
1. **資料庫安全（Supabase RLS）與前後端權限同步：** 剛開始導入 PDF 上傳與訪客回饋時，頻繁遇到 PostgreSQL `42501` 權限錯誤。透過深入理解 JWT 轉發機制與 PostgREST `returning="minimal"` 行為，學會在「不關閉 RLS」的前提下正確設計安全策略。
2. **多語言支援的範疇取捨：** 起初嘗試翻譯整個網站的所有文字，卻導致部分法規長文與動態資料難以維護且容易翻譯失準。後來果斷重構為「介面三語化（UI-Only）＋ 正文維持英文/原文 ＋ AI 助理三語即時回覆」，大幅提升了系統穩定度與維護性。
3. **AI 協作的工程紀律：** 透過建立 `AGENTS.md`、要求 AI 修改前先盤點現有架構、資料庫變更必須產出獨立 SQL Migration 並經人工審查，避免了 AI 擅自重建專案或破壞既有資料的風險。

### 7.2 目前系統限制
1. **後端尚未部署至雲端：** 目前 FastAPI 後端與 AI/RAG 功能運行於本機（`127.0.0.1:8000`），GitHub Pages 上的公開版本仍以靜態指南為主。
2. **向量嵌入模型目前為本機備援模式：** 因本機尚未填入 `GOOGLE_API_KEY`，目前 `embedding_service.py` 使用本地 768 維雜湊向量備援，跨語言 PDF 語意檢索精準度有待啟用 Google `text-embedding-004` 後進一步提升。
3. **PDF 切塊尚未加入重疊字元（Overlap）：** `pdf_processor.py` 目前依段落切塊（< 600 字元），尚未實作跨段落重疊視窗，長段落語意銜接可再優化。
4. **頁尾聯絡信箱為預設佔位值：** `assets/js/main.js` 中的 `contact@mingalarmate.example` 可替換為實際聯絡信箱。

### 7.3 未來改進方向
1. 將 FastAPI 後端部署至 Render / Railway 等雲端平台，讓公開的 GitHub Pages 網站也能直接連線 AI 助理與社群功能。
2. 申請並設定 `GOOGLE_API_KEY` 以啟用真正的 `text-embedding-004` 語意向量檢索，並於 PDF 切塊邏輯補上字元重疊（Overlap）與更細緻的頁碼定位。
3. 擴充經人工校對的緬甸語與繁體中文官方留學指南文章，並與校內國際學生社團合作收集真實回饋。

---

## 8. Demo 影片

- **YouTube 專案介紹影片（3 分鐘以內）：** `[尚未填入 — 請同學錄製上傳至 YouTube 後提供連結，我們將同步更新至首頁 index.html 與最終 PDF 報告]`
- **展示腳本與時間分配：** 請參閱 [demo-script.md](file:///D:/Generative%20AI/MingalarMate/submission/demo-script.md)。
