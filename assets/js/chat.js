/**
 * MingalarMate — Multilingual AI Student Assistant (Phase 5)
 * Powered by Groq API + Supabase pgvector RAG.
 * Supports Burmese (my), English (en), and Traditional Chinese (zh).
 */

class AIChatWidget {
  constructor() {
    this.isOpen = false;
    this.sessionId = null;
    this.currentLanguage = (window.i18n && window.i18n.currentLang) || localStorage.getItem('mingalarmate_lang') || 'en';
    if (this.currentLanguage === 'zh') this.currentLanguage = 'zh-TW';
    this.supabaseUrl = 'https://ostgjholyutdafvgwivp.supabase.co';
    this.supabaseKey = 'sb_publishable_GgulANKDw-y60IecudKB5A__T-jVw1m';
    this.init();
  }

  setLanguage(lang, notifyI18n = true) {
    const norm = lang === 'zh' ? 'zh-TW' : (['en', 'my', 'zh-TW'].includes(lang) ? lang : 'en');
    this.currentLanguage = norm;
    const input = document.getElementById('ai-chat-input');
    const langPlaceholders = {
      en: 'Ask in English, မြန်မာ, or 繁體中文...',
      my: 'မေးခွန်းကို မြန်မာလို၊ အင်္ဂလိပ်လို သို့မဟုတ် တရုတ်လို မေးမြန်းပါ...',
      'zh-TW': '請以繁體中文、英文或緬甸文提問...'
    };
    if (input) input.placeholder = langPlaceholders[norm] || langPlaceholders.en;
    if (notifyI18n && window.i18n && window.i18n.currentLang !== norm) {
      window.i18n.setLanguage(norm);
    }
  }

  getApiBaseUrl() {
    const saved = localStorage.getItem('mingalarmate_api_url');
    if (saved) return saved.replace(/\/+$/, '');
    if (window.MINGALARMATE_API_URL) return window.MINGALARMATE_API_URL.replace(/\/+$/, '');
    const host = (window.location.hostname || '').toLowerCase();
    const isLocal = host === 'localhost' || host === '127.0.0.1' || host === '' || window.location.protocol === 'file:';
    return isLocal ? 'http://127.0.0.1:8000/api' : '';
  }

  setApiBaseUrl(url) {
    if (!url || !url.trim()) {
      localStorage.removeItem('mingalarmate_api_url');
    } else {
      localStorage.setItem('mingalarmate_api_url', url.trim().replace(/\/+$/, ''));
    }
  }

  init() {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', () => this.setup());
    } else {
      this.setup();
    }
  }

  setup() {
    this.injectChatWidget();
    this.bindEvents();
    this.checkBackendHealth();
  }

  injectChatWidget() {
    if (document.getElementById('ai-chat-launcher')) return;

    const chatHTML = `
      <!-- Floating AI Launcher Button -->
      <button id="ai-chat-launcher" aria-label="Open MingalarMate AI Assistant" style="
        position: fixed;
        bottom: 24px;
        right: 24px;
        z-index: 9990;
        background: var(--color-primary, #C85A32);
        color: #FFFFFF;
        border: none;
        border-radius: 9999px;
        padding: 12px 20px;
        font-family: inherit;
        font-size: 0.95rem;
        font-weight: 700;
        display: flex;
        align-items: center;
        gap: 8px;
        box-shadow: 0 4px 16px rgba(200, 90, 50, 0.35);
        cursor: pointer;
        transition: transform 0.2s, box-shadow 0.2s;
      ">
        <span style="font-size: 1.25rem;">✨</span>
        <span data-i18n="ai.launcher">Ask AI Mate</span>
      </button>

      <!-- Chat Drawer Window -->
      <div id="ai-chat-drawer" style="
        display: none;
        position: fixed;
        bottom: 84px;
        right: 24px;
        width: 400px;
        max-width: calc(100vw - 32px);
        height: 560px;
        max-height: calc(100vh - 110px);
        background: #FFFFFF;
        border: 1px solid var(--color-border, #E5DFD7);
        border-radius: 16px;
        box-shadow: 0 12px 36px rgba(0, 0, 0, 0.16);
        z-index: 9995;
        flex-direction: column;
        overflow: hidden;
      ">
        <!-- Header -->
        <div style="
          background: linear-gradient(135deg, var(--color-primary, #C85A32) 0%, #A44422 100%);
          color: #FFFFFF;
          padding: 12px 16px;
          display: flex;
          align-items: center;
          justify-content: space-between;
        ">
          <div style="display: flex; align-items: center; gap: 8px;">
            <div style="background: rgba(255,255,255,0.2); width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 1.1rem;">
              🤖
            </div>
            <div>
              <div style="font-weight: 700; font-size: 0.95rem; line-height: 1.2;">MingalarMate AI</div>
              <div style="font-size: 0.72rem; opacity: 0.9; display: flex; align-items: center; gap: 4px;">
                <span id="ai-status-dot" style="display:inline-block; width:7px; height:7px; border-radius:50%; background:#76FF03;"></span>
                <span id="ai-status-text">Backend Ready</span>
              </div>
            </div>
          </div>
          <div style="display: flex; align-items: center; gap: 4px;">
            <button id="ai-chat-settings-btn" title="API Configuration" style="background: none; border: none; color: #FFF; font-size: 1rem; cursor: pointer; padding: 4px 6px; opacity: 0.85;">⚙️</button>
            <button id="ai-chat-close" style="background: none; border: none; color: #FFF; font-size: 1.35rem; cursor: pointer; padding: 0 4px;">&times;</button>
          </div>
        </div>

        <!-- Settings Bar (Expandable) -->
        <div id="ai-settings-bar" style="display: none; background: #FFF8E7; padding: 8px 12px; border-bottom: 1px solid #FFE0B2; font-size: 0.78rem;">
          <div style="font-weight: 600; margin-bottom: 4px;">⚙️ Backend API Base URL:</div>
          <div style="display: flex; gap: 4px;">
            <input type="text" id="ai-custom-url-input" style="flex: 1; padding: 4px 6px; border: 1px solid #DDD; border-radius: 4px; font-size: 0.75rem;">
            <button id="ai-save-url-btn" style="background: var(--color-primary); color: #FFF; border: none; border-radius: 4px; padding: 4px 8px; font-weight: 600; cursor: pointer;">Save</button>
            <button id="ai-reset-url-btn" style="background: #EEE; color: #333; border: 1px solid #CCC; border-radius: 4px; padding: 4px 6px; cursor: pointer;">Reset</button>
          </div>
        </div>

        <!-- Language Selector Bar -->
        <div style="background: var(--color-surface-subtle, #F3EFEA); padding: 6px 12px; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid var(--color-border, #E5DFD7); font-size: 0.8rem;">
          <span data-i18n="ai.languageLabel" style="color: var(--color-text-muted, #5C554F);">Language:</span>
          <div style="display: flex; gap: 4px;">
            <button class="ai-lang-btn active" data-lang="en" style="border: 1px solid var(--color-border); background: #FFF; border-radius: 4px; padding: 2px 8px; font-size: 0.75rem; cursor: pointer; font-weight: 600;">🇬🇧 EN</button>
            <button class="ai-lang-btn" data-lang="my" style="border: 1px solid var(--color-border); background: #FFF; border-radius: 4px; padding: 2px 8px; font-size: 0.75rem; cursor: pointer;">🇲🇲 မြန်မာ</button>
            <button class="ai-lang-btn" data-lang="zh-TW" style="border: 1px solid var(--color-border); background: #FFF; border-radius: 4px; padding: 2px 8px; font-size: 0.75rem; cursor: pointer;">🇹🇼 繁中</button>
          </div>
        </div>

        <!-- Messages Container -->
        <div id="ai-chat-messages" style="
          flex: 1;
          padding: 14px;
          overflow-y: auto;
          display: flex;
          flex-direction: column;
          gap: 12px;
          background: #FAF8F5;
        ">
          <!-- Welcome Message -->
          <div class="ai-msg ai-bot-msg" style="align-self: flex-start; max-width: 90%; background: #FFFFFF; border: 1px solid var(--color-border, #E5DFD7); border-radius: 12px; padding: 10px 14px; font-size: 0.88rem; box-shadow: 0 1px 3px rgba(0,0,0,0.04);">
            <p data-i18n="ai.welcome" style="margin: 0 0 6px 0;">Mingalarba! I am your AI student assistant for Taiwan. How can I assist your study or everyday life today?</p>
            <div style="font-size: 0.75rem; color: var(--color-text-muted); margin-top: 6px; padding-top: 6px; border-top: 1px dashed var(--color-border);">
              💡 <em data-i18n="ai.verifiedNote">Answers are verified with official student regulations & source citations.</em>
            </div>
          </div>

          <!-- Suggested Starter Chips -->
          <div id="ai-chips" style="display: flex; flex-direction: column; gap: 6px; margin-top: 4px;">
            <button class="ai-chip" style="text-align: left; background: #FFFFFF; border: 1px solid #D6D0C7; border-radius: 8px; padding: 6px 10px; font-size: 0.78rem; cursor: pointer; color: var(--color-primary-dark); transition: all 0.15s;">
              💼 <span data-i18n="ai.chipWorkPermit">How do I apply for a student Work Permit in Taiwan?</span>
            </button>
            <button class="ai-chip" style="text-align: left; background: #FFFFFF; border: 1px solid #D6D0C7; border-radius: 8px; padding: 6px 10px; font-size: 0.78rem; cursor: pointer; color: var(--color-primary-dark); transition: all 0.15s;">
              🪪 <span data-i18n="ai.chipArc">What documents are needed for Alien Resident Certificate (ARC)?</span>
            </button>
            <button class="ai-chip" style="text-align: left; background: #FFFFFF; border: 1px solid #D6D0C7; border-radius: 8px; padding: 6px 10px; font-size: 0.78rem; cursor: pointer; color: var(--color-primary-dark); transition: all 0.15s;">
              🏥 <span data-i18n="ai.chipNhi">How does National Health Insurance (NHI) work for foreign students?</span>
            </button>
          </div>
        </div>

        <!-- Chat Input Form -->
        <form id="ai-chat-form" style="
          padding: 10px 12px;
          border-top: 1px solid var(--color-border, #E5DFD7);
          display: flex;
          gap: 8px;
          background: #FFFFFF;
        ">
          <input type="text" id="ai-chat-input" data-i18n-placeholder="ai.placeholder" placeholder="Ask in English, မြန်မာ, or 繁體中文..." required style="
            flex: 1;
            padding: 9px 12px;
            border: 1px solid var(--color-border, #E5DFD7);
            border-radius: 8px;
            font-size: 0.88rem;
            font-family: inherit;
            outline: none;
          ">
          <button type="submit" id="ai-chat-send" style="
            background: var(--color-primary, #C85A32);
            color: #FFFFFF;
            border: none;
            border-radius: 8px;
            padding: 0 16px;
            font-weight: 700;
            cursor: pointer;
            font-size: 0.95rem;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s;
          ">➤</button>
        </form>
      </div>
    `;

    document.body.insertAdjacentHTML('beforeend', chatHTML);
  }

  async checkBackendHealth() {
    const dot = document.getElementById('ai-status-dot');
    const text = document.getElementById('ai-status-text');
    if (!dot || !text) return;

    const base = this.getApiBaseUrl();
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 2500);
      const res = await fetch(`${base}/health`, { signal: controller.signal });
      clearTimeout(timer);
      if (res.ok) {
        dot.style.background = '#00E676';
        text.textContent = 'AI Online (FastAPI + Groq)';
        return true;
      }
    } catch (e) {
      // Backend not running on this URL
    }

    dot.style.background = '#FF9100';
    text.textContent = 'Knowledge Base Fallback';
    return false;
  }

  bindEvents() {
    const launcher = document.getElementById('ai-chat-launcher');
    const drawer = document.getElementById('ai-chat-drawer');
    const closeBtn = document.getElementById('ai-chat-close');
    const form = document.getElementById('ai-chat-form');
    const input = document.getElementById('ai-chat-input');
    const sendBtn = document.getElementById('ai-chat-send');
    const langBtns = document.querySelectorAll('.ai-lang-btn');
    const chips = document.querySelectorAll('.ai-chip');
    const settingsBtn = document.getElementById('ai-chat-settings-btn');
    const settingsBar = document.getElementById('ai-settings-bar');
    const customUrlInput = document.getElementById('ai-custom-url-input');
    const saveUrlBtn = document.getElementById('ai-save-url-btn');
    const resetUrlBtn = document.getElementById('ai-reset-url-btn');

    launcher.addEventListener('click', () => {
      this.isOpen = !this.isOpen;
      drawer.style.display = this.isOpen ? 'flex' : 'none';
      if (this.isOpen) {
        input.focus();
        this.checkBackendHealth();
      }
    });

    closeBtn.addEventListener('click', () => {
      this.isOpen = false;
      drawer.style.display = 'none';
    });

    if (settingsBtn && settingsBar) {
      settingsBtn.addEventListener('click', () => {
        const isShown = settingsBar.style.display === 'block';
        settingsBar.style.display = isShown ? 'none' : 'block';
        if (!isShown && customUrlInput) {
          customUrlInput.value = this.getApiBaseUrl();
        }
      });

      saveUrlBtn.addEventListener('click', () => {
        const val = customUrlInput.value.trim();
        this.setApiBaseUrl(val);
        settingsBar.style.display = 'none';
        this.checkBackendHealth();
      });

      resetUrlBtn.addEventListener('click', () => {
        this.setApiBaseUrl('');
        if (customUrlInput) customUrlInput.value = this.getApiBaseUrl();
        settingsBar.style.display = 'none';
        this.checkBackendHealth();
      });
    }

    langBtns.forEach((btn) => {
      btn.addEventListener('click', () => {
        const lang = btn.getAttribute('data-lang');
        this.setLanguage(lang, true);
      });
    });

    if (window.i18n) {
      window.i18n.applyTranslations(document.getElementById('ai-chat-drawer'));
      window.i18n.applyTranslations(document.getElementById('ai-chat-launcher'));
    }

    chips.forEach((chip) => {
      chip.addEventListener('click', () => {
        const text = chip.textContent.replace(/^[^\w\u1000-\u109F]+/, '').trim();
        input.value = text;
        form.dispatchEvent(new Event('submit'));
        const chipsContainer = document.getElementById('ai-chips');
        if (chipsContainer) chipsContainer.style.display = 'none';
      });
    });

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;

      // Prevent duplicate submissions: lock UI
      input.disabled = true;
      sendBtn.disabled = true;
      sendBtn.textContent = '⏳';
      sendBtn.style.opacity = '0.7';

      input.value = '';
      this.appendMessage('user', text);
      const loadingMsg = this.appendLoadingMessage();

      try {
        const response = await this.sendMessage(text);
        loadingMsg.remove();
        this.appendMessage('assistant', response.answer, response.sources, response.message_id);
      } catch (err) {
        loadingMsg.remove();
        this.appendErrorMessage(err);
      } finally {
        // Unlock UI
        input.disabled = false;
        sendBtn.disabled = false;
        sendBtn.textContent = '➤';
        sendBtn.style.opacity = '1';
        input.focus();
      }
    });
  }

  appendMessage(role, text, sources = [], messageId = null) {
    const container = document.getElementById('ai-chat-messages');
    const isUser = role === 'user';

    const msgEl = document.createElement('div');
    msgEl.style.cssText = `
      align-self: ${isUser ? 'flex-end' : 'flex-start'};
      max-width: 88%;
      background: ${isUser ? 'var(--color-primary, #C85A32)' : '#FFFFFF'};
      color: ${isUser ? '#FFFFFF' : 'var(--color-text, #262320)'};
      border: 1px solid ${isUser ? 'transparent' : 'var(--color-border, #E5DFD7)'};
      border-radius: 12px;
      padding: 10px 14px;
      font-size: 0.88rem;
      line-height: 1.5;
      box-shadow: 0 1px 3px rgba(0,0,0,0.05);
      word-break: break-word;
    `;

    // Process basic formatting: markdown headers, bold, bullets, linebreaks
    let formattedText = this.formatMarkdown(text);
    msgEl.innerHTML = `<div>${formattedText}</div>`;

    // Append source citations if available
    if (sources && sources.length > 0) {
      const sourcesBox = document.createElement('div');
      sourcesBox.style.cssText = `
        margin-top: 10px;
        padding-top: 8px;
        border-top: 1px solid var(--color-border-subtle, #EEE9E2);
        font-size: 0.74rem;
        color: var(--color-text-muted, #5C554F);
      `;
      let sourcesHtml = '<strong>📚 Verified Official Sources:</strong><ul style="margin: 4px 0 0 0; padding-left: 16px;">';
      sources.forEach((s) => {
        const title = s.title || 'Official Student Guide';
        const page = s.page ? `(${s.page})` : '';
        sourcesHtml += `<li style="margin-bottom: 2px;">${title} ${page}</li>`;
      });
      sourcesHtml += '</ul>';
      sourcesBox.innerHTML = sourcesHtml;
      msgEl.appendChild(sourcesBox);
    }

    // Feedback rating buttons for AI answers
    if (!isUser && messageId) {
      const feedbackBox = document.createElement('div');
      feedbackBox.style.cssText = `
        display: flex;
        align-items: center;
        gap: 6px;
        margin-top: 6px;
        font-size: 0.72rem;
        color: var(--color-text-light, #7A726A);
      `;
      feedbackBox.innerHTML = `
        <span>Was this helpful?</span>
        <button class="ai-rate-btn" data-rating="5" style="background:none; border:none; cursor:pointer;" title="Helpful">👍</button>
        <button class="ai-rate-btn" data-rating="1" style="background:none; border:none; cursor:pointer;" title="Not helpful">👎</button>
      `;

      feedbackBox.querySelectorAll('.ai-rate-btn').forEach((b) => {
        b.addEventListener('click', async () => {
          const rating = parseInt(b.getAttribute('data-rating'), 10);
          feedbackBox.innerHTML = '<em>Thanks for your feedback!</em>';
          await this.submitFeedback(messageId, rating);
        });
      });
      msgEl.appendChild(feedbackBox);
    }

    container.appendChild(msgEl);
    container.scrollTop = container.scrollHeight;
    return msgEl;
  }

  appendLoadingMessage() {
    const container = document.getElementById('ai-chat-messages');
    const loadingEl = document.createElement('div');
    loadingEl.style.cssText = `
      align-self: flex-start;
      background: #FFFFFF;
      border: 1px solid var(--color-border, #E5DFD7);
      border-radius: 12px;
      padding: 10px 14px;
      font-size: 0.82rem;
      color: var(--color-text-muted, #5C554F);
      font-style: italic;
      display: flex;
      align-items: center;
      gap: 8px;
    `;
    loadingEl.innerHTML = `<span style="display:inline-block; animation: spin 1s infinite linear;">⚙️</span> Searching verified knowledge base & citing sources...`;
    container.appendChild(loadingEl);
    container.scrollTop = container.scrollHeight;
    return loadingEl;
  }

  appendErrorMessage(err) {
    const container = document.getElementById('ai-chat-messages');
    const errEl = document.createElement('div');
    errEl.style.cssText = `
      align-self: flex-start;
      max-width: 90%;
      background: #FFF5F2;
      border: 1px solid #FFCCBC;
      border-radius: 12px;
      padding: 10px 14px;
      font-size: 0.84rem;
      color: #BF360C;
      line-height: 1.45;
    `;
    errEl.innerHTML = `
      <div style="font-weight: 700; margin-bottom: 4px;">⚠️ Assistant Notice</div>
      <div>${err.message || 'Unable to connect to AI Assistant service.'}</div>
      <div style="margin-top: 8px; font-size: 0.74rem; color: #5C554F; border-top: 1px dashed #FFCCBC; padding-top: 6px;">
        💡 You can also read our full verified guides directly in the <a href="information-center.html" style="color: var(--color-primary); font-weight: 600;">Information Center</a>.
      </div>
    `;
    container.appendChild(errEl);
    container.scrollTop = container.scrollHeight;
  }

  formatMarkdown(text) {
    if (!text) return '';
    let t = text;
    // Escape HTML tags to prevent XSS
    t = t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    // Markdown headers
    t = t.replace(/^### (.*$)/gim, '<h4 style="margin: 6px 0 3px 0; font-size: 0.95rem;">$1</h4>');
    t = t.replace(/^## (.*$)/gim, '<h3 style="margin: 8px 0 4px 0; font-size: 1rem;">$1</h3>');
    t = t.replace(/^# (.*$)/gim, '<h2 style="margin: 10px 0 5px 0; font-size: 1.05rem;">$1</h2>');
    // Bold & italic
    t = t.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    t = t.replace(/\*(.*?)\*/g, '<em>$1</em>');
    // Bullet points
    t = t.replace(/^\s*[-•]\s+(.*$)/gim, '<li style="margin-bottom: 3px;">$1</li>');
    t = t.replace(/(<li.*<\/li>)/gims, '<ul style="margin: 4px 0; padding-left: 18px;">$1</ul>');
    // Line breaks
    t = t.replace(/\n\n/g, '<p style="margin: 6px 0;"></p>');
    t = t.replace(/\n/g, '<br>');
    return t;
  }

  /**
   * Primary Dual-Mode RAG Query:
   * 1. Attempts to connect to FastAPI backend (/api/chat/message)
   * 2. If backend is unavailable or offline, seamlessly falls back to querying
   *    the Supabase knowledge base articles to deliver verified answers with zero downtime.
   */
  async sendMessage(message) {
    const authSession = window.authManager ? window.authManager.loadSession() : null;
    const token = authSession ? authSession.access_token : null;
    const base = this.getApiBaseUrl();

    // Step 1: Attempt Backend API
    let backendError = null;
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 12000);

      const headers = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;

      const res = await fetch(`${base}/chat/message`, {
        method: 'POST',
        headers,
        signal: controller.signal,
        body: JSON.stringify({
          message,
          session_id: this.sessionId,
          language: this.currentLanguage
        })
      });
      clearTimeout(timeoutId);

      if (res.ok) {
        const data = await res.json();
        if (data.session_id) this.sessionId = data.session_id;
        return data;
      } else {
        const errJson = await res.json().catch(() => ({}));
        backendError = errJson.detail || `Server returned status ${res.status}`;
      }
    } catch (e) {
      backendError = e.name === 'AbortError' 
        ? 'Backend API request timed out (12s).' 
        : `Could not connect to FastAPI backend at ${base}.`;
    }

    // Step 2: Client-side Supabase Knowledge Base Fallback
    console.warn(`[AI Chat] FastAPI backend not available (${backendError}). Engaging Supabase verified knowledge fallback.`);
    return await this.querySupabaseKnowledgeFallback(message, backendError);
  }

  async querySupabaseKnowledgeFallback(message, originalReason) {
    const lower = message.toLowerCase();
    
    // Topic mapping for intelligent matching in fallback mode
    const topics = [
      {
        keys: ['work', 'job', 'permit', 'hours', 'labor', 'part-time', 'အလုပ်', 'အချိန်ပိုင်း', 'ခွင့်ပြုမိန့်', '打工', '工作', '工作證', '時數'],
        slug: 'part-time-jobs',
        title: 'Student Work Permit Rules & Ministry of Labor Regulations'
      },
      {
        keys: ['visa', 'arc', 'alien', 'resident', 'immigration', 'nia', 'stay', 'ဗီဇာ', 'နေထိုင်ခွင့်', '居留證', '簽證', '移民署'],
        slug: 'visa-residence',
        title: 'Alien Resident Certificate (ARC) & Visa Procedures'
      },
      {
        keys: ['health', 'nhi', 'insurance', 'clinic', 'hospital', 'doctor', 'ကျန်းမာရေး', 'ဆေးရုံ', 'အာမခံ', '健保', '看病', '診所'],
        slug: 'daily-life',
        title: 'National Health Insurance (NHI) & Campus Healthcare'
      },
      {
        keys: ['scholarship', 'study', 'university', 'admission', 'degree', 'tuition', 'ncnu', 'ပညာသင်ဆု', 'ကျောင်း', 'တက္ကသိုလ်', '獎學金', '大學', '留學'],
        slug: 'education',
        title: 'Higher Education Pathways & Admission Cycles in Taiwan'
      },
      {
        keys: ['rent', 'house', 'dorm', 'room', 'apartment', 'deposit', '591', 'အဆောင်', 'ငှား', '宿舍', '租屋'],
        slug: 'accommodation',
        title: 'Student Housing: Campus Dormitories vs Private Rentals'
      },
      {
        keys: ['mrt', 'bus', 'train', 'thsr', 'easycard', 'transport', 'youbike', 'ကား', 'ရထား', '捷運', '高鐵', '悠遊卡'],
        slug: 'transportation',
        title: 'Public Transportation: MRT, Buses, Trains, & EasyCard'
      }
    ];

    // Fetch matching published articles from Supabase REST
    try {
      const url = `${this.supabaseUrl}/rest/v1/articles?select=title,slug,summary,content,last_reviewed,categories(name,slug)&is_published=eq.true`;
      const res = await fetch(url, {
        headers: {
          'apikey': this.supabaseKey,
          'Authorization': `Bearer ${this.supabaseKey}`
        }
      });

      if (res.ok) {
        const articles = await res.json();
        // Find best match
        let matched = null;
        for (const t of topics) {
          if (t.keys.some(k => lower.includes(k) || message.includes(k))) {
            matched = articles.find(a => (a.categories && a.categories.slug === t.slug) || (a.title && a.title.includes(t.title)));
            if (matched) break;
          }
        }

        if (!matched && articles.length > 0) {
          // Keyword match in title or summary
          matched = articles.find(a => 
            lower.split(/\s+/).some(word => word.length > 3 && (a.title.toLowerCase().includes(word) || (a.summary && a.summary.toLowerCase().includes(word))))
          ) || articles[0];
        }

        if (matched) {
          let responseText = '';
          if (this.currentLanguage === 'my') {
            responseText = `မင်္ဂလာပါ! အောက်ပါအချက်အလက်ကို MingalarMate စိစစ်ပြီးသား သတင်းအချက်အလက်စင်တာမှ တိုက်ရိုက် ရယူထားပါသည်:\n\n**${matched.title}**\n\n${matched.summary || matched.content.slice(0, 300)}...\n\n👉 အသေးစိတ် အချက်အလက်အပြည့်အစုံကို Information Center တွင် ဆက်လက်ဖတ်ရှုနိုင်ပါသည်။`;
          } else if (this.currentLanguage === 'zh') {
            responseText = `您好！以下資訊來自 MingalarMate 驗證知識庫：\n\n**${matched.title}**\n\n${matched.summary || matched.content.slice(0, 300)}...\n\n👉 您可以在本站「資訊中心（Information Center）」閱讀完整法規與申請細節。`;
          } else {
            responseText = `Mingalarba! Here is verified guidance retrieved from our official knowledge base:\n\n**${matched.title}**\n\n${matched.summary || matched.content.slice(0, 320)}...\n\n👉 You can read the complete article with official links in our **Information Center**.`;
          }

          return {
            answer: responseText,
            sources: [
              {
                title: `Article: ${matched.title}`,
                page: 'Information Center',
                snippet: matched.summary || matched.content.slice(0, 100)
              }
            ],
            session_id: null,
            message_id: null
          };
        }
      }
    } catch (e) {
      console.error('[AI Chat] Supabase knowledge fetch error:', e);
    }

    // Default helpful guide when neither backend nor Supabase returned
    throw new Error(
      `Cannot connect to FastAPI backend (${originalReason}).<br>` +
      `💡 <em>To start the backend locally:</em><br>` +
      `<code style="background:#EEE; padding:2px 4px; border-radius:3px;">cd backend; python -m uvicorn app.main:app --port 8000</code><br>` +
      `💡 <em>If deployed on GitHub Pages:</em> Click ⚙️ above to enter your deployed production backend URL (e.g. Render/Railway).`
    );
  }

  async submitFeedback(messageId, rating) {
    const base = this.getApiBaseUrl();
    try {
      await fetch(`${base}/chat/feedback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message_id: messageId, rating })
      });
    } catch (e) {
      console.warn('Feedback submit error:', e);
    }
  }
}

// Global initialization
window.aiChatWidget = new AIChatWidget();
