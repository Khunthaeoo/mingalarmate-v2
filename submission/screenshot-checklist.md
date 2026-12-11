# MingalarMate — Screenshot Evidence Checklist (Phase 4)

請在啟動本機前後端伺服器後，依下列清單逐項截圖並儲存於 `submission/evidence/` 資料夾中。  
截圖完成後通知我，我將協助將所有圖片排版整合進最終的 `submission/final-report.pdf`。

**啟動本機環境指令提醒（若伺服器尚未開啟，可請我直接幫你啟動）：**
- 前端預覽：`http://127.0.0.1:5500/index.html`
- 後端 API：`http://127.0.0.1:8000`

---

## 必拍截圖清單（10 項）

| 編號 | 建議檔名（存入 `submission/evidence/`） | 頁面 / 操作步驟 | 畫面中必須清楚呈現的重點 |
| :---: | :--- | :--- | :--- |
| **1** | `01-homepage.png` | 開啟 `http://127.0.0.1:5500/index.html` | 首頁 Hero 區塊、精簡 5 項頂部導覽列（Home/Study/Living/Jobs/About）、右上角三語選單（English / 繁體中文 / မြန်မာ）。可再多拍一張展開側邊欄 `01b-sidebar.png`。 |
| **2** | `02-login-profile.png` | 點擊右上角 Sign In 登入後，開啟 `pages/profile.html` | 登入成功的學生姓名／頭像、個人檔案卡片與 4 分頁「My Activity」（若 Migration 006 已執行，可一併呈現大頭貼與編輯表單）。 |
| **3** | `03-info-center.png` | 開啟 `pages/information-center.html` | 關鍵字搜尋欄、六大主題分類按鈕與從 Supabase 載入的文章卡片。 |
| **4** | `04-ai-assistant.png` | 點擊右下角 `Ask AI Mate`，選擇語言（如 `繁體中文` 或 `မြန်မာ`）並提問 | AI 助理完整視窗、語言切換按鈕、學生輸入的問題與 AI 生成的自然語言回覆。 |
| **5** | `05-rag-citations.png` | 接續第 4 張，捲動至 AI 回覆底部（或同時開啟瀏覽器 DevTools Network 檢視 `POST /api/chat/message` 回傳 JSON） | 清楚顯示 **Verified Official Sources（來源引註）** 以及回傳 JSON 中的 `"model": "openai/gpt-oss-120b"`（可作為使用該模型的直接技術證據！）。 |
| **6** | `06-admin-pdf-rag.png` | 以管理員帳號開啟 `pages/admin.html` → 切換至 **PDF Knowledge Base (RAG)** 分頁 | PDF 上傳介面、已入庫文件清單與 `pgvector` Chunks 數量。 |
| **7** | `07-community-forum.png` | 開啟 `pages/community-forum.html` | 頂部 **Popular Posts（熱門貼文）**、最新/最受歡迎排序按鈕、一則展開的討論串（含留言與巢狀回覆、按讚按鈕）。 |
| **8** | `08-campus-events.png` | 開啟 `pages/events.html` | 活動卡片（含台灣時間排程、報名狀態徽章、Register/Registered 狀態）；可加拍一張主辦人的 `Manage Registrations` 彈窗（`08b-event-registrations.png`）。 |
| **9** | `09-admin-dashboard.png` | 開啟 `pages/admin.html`（總覽與 Event Management / User Management 分頁） | 4 張 KPI 統計卡片、5 個管理分頁、完整活動管理或使用者清單畫面。 |
| **10** | `10-dev-evidence.png` | 擷取開發與驗證證據（擇 1–2 張）：<br>(a) `backend/app/services/rag_service.py` 顯示 `GROQ_MODEL = "openai/gpt-oss-120b"`<br>(b) Antigravity 協作修正 RLS 或多語言的對話畫面<br>(c) 頁尾 Contact Us 與 Feedback 表單成功送出畫面 | 證明專案真實開發過程、AI 模型設定與除錯成果。 |

---

## 截圖品質小提醒
- 建議瀏覽器視窗寬度維持在 **1280px ～ 1440px**，縮放 **100%**，確保放進 A4 PDF 後文字依然清晰可讀。
- 截圖時請**遮蔽或避開任何 `.env` 檔案中的 API 金鑰、密碼或個人敏感資訊**。
- Windows 快速截圖可使用 `Win + Shift + S`，將圖片存成 `.png` 放進 `D:\Generative AI\MingalarMate\submission\evidence\` 即可。
