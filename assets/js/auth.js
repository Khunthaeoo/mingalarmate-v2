/**
 * MingalarMate — Supabase Direct Auth & Profile Client (Phase 2)
 * Zero external libraries: uses native fetch() against Supabase Auth & REST API.
 * Supports Trilingual Preferences: English (en), Burmese (my), Traditional Chinese (zh).
 */

const SUPABASE_CONFIG = {
  url: 'https://ostgjholyutdafvgwivp.supabase.co',
  anonKey: 'sb_publishable_GgulANKDw-y60IecudKB5A__T-jVw1m',
  storageKey: 'mingalarmate_auth_session'
};

class AuthManager {
  constructor() {
    this.session = this.loadSession();
    this.userProfile = null;
    this.pendingAction = null;
    this._refreshPromise = null;
    this.init();
  }

  getHeaders(includeAuth = false) {
    const headers = {
      'Content-Type': 'application/json',
      'apikey': SUPABASE_CONFIG.anonKey
    };
    if (includeAuth && this.session && this.session.access_token) {
      headers['Authorization'] = `Bearer ${this.session.access_token}`;
    }
    return headers;
  }

  loadSession() {
    try {
      const raw = localStorage.getItem(SUPABASE_CONFIG.storageKey);
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      console.warn('Failed to parse auth session from localStorage', e);
      return null;
    }
  }

  saveSession(sessionData, options = {}) {
    const { silent = false } = options;
    if (sessionData && !sessionData.expires_at && sessionData.expires_in) {
      sessionData.expires_at = Math.floor(Date.now() / 1000) + Number(sessionData.expires_in);
    }
    this.session = sessionData;
    if (sessionData) {
      localStorage.setItem(SUPABASE_CONFIG.storageKey, JSON.stringify(sessionData));
    } else {
      localStorage.removeItem(SUPABASE_CONFIG.storageKey);
      this.userProfile = null;
    }
    this.updateHeaderUI();
    if (!silent) {
      window.dispatchEvent(new CustomEvent('mingalarmate:auth-changed', {
        detail: { authenticated: this.isAuthenticated(), user: this.getUser() }
      }));
    }
  }

  isAuthenticated() {
    return !!(this.session && this.session.access_token);
  }

  getAccessToken() {
    return (this.session && this.session.access_token) ? this.session.access_token : null;
  }

  /**
   * Returns true if the stored access token is missing, expired, or expires within bufferSeconds (default 60s).
   */
  isTokenExpired(bufferSeconds = 60) {
    if (!this.session || !this.session.access_token) return true;
    const expiresAt = Number(this.session.expires_at);
    if (!expiresAt || Number.isNaN(expiresAt)) return false;
    const nowSeconds = Math.floor(Date.now() / 1000);
    return nowSeconds >= (expiresAt - bufferSeconds);
  }

  /**
   * Refreshes the Supabase access token using the stored refresh_token.
   * - Single-flight lock: all concurrent callers share one in-flight refresh promise.
   * - Stale-response guard: never overwrites a session if the user logged out or switched accounts mid-refresh.
   * - Saves silently on success (no redundant auth-changed reload), and clears + dispatches auth-changed on 400/401.
   * - Preserves stored session on temporary network/server errors.
   */
  async refreshSession() {
    if (this._refreshPromise) {
      return this._refreshPromise;
    }
    this._refreshPromise = this._performRefresh().finally(() => {
      this._refreshPromise = null;
    });
    return this._refreshPromise;
  }

  async _performRefresh() {
    if (!this.session || !this.session.refresh_token) {
      if (this.session) {
        this.saveSession(null);
      }
      return {
        ok: false,
        expired: true,
        temporary: false,
        reason: 'missing_refresh_token',
        message: 'Your session has expired. Please sign in again.'
      };
    }

    const startingRefreshToken = this.session.refresh_token;
    const url = `${SUPABASE_CONFIG.url}/auth/v1/token?grant_type=refresh_token`;
    try {
      const res = await fetch(url, {
        method: 'POST',
        headers: this.getHeaders(false),
        body: JSON.stringify({ refresh_token: startingRefreshToken })
      });

      let data = null;
      try {
        data = await res.json();
      } catch (e) {
        data = null;
      }

      // Guard against stale response if user signed out or logged in as another account while refresh was in flight
      if (!this.session || this.session.refresh_token !== startingRefreshToken) {
        return {
          ok: false,
          expired: false,
          temporary: false,
          reason: 'session_changed',
          message: 'Session changed while refreshing.'
        };
      }

      if (res.ok && data && data.access_token) {
        const mergedSession = {
          ...this.session,
          ...data,
          user: data.user || this.session.user || null
        };
        if (!mergedSession.expires_at && mergedSession.expires_in) {
          mergedSession.expires_at = Math.floor(Date.now() / 1000) + Number(mergedSession.expires_in);
        }
        // Silent save avoids redundant page reloads (e.g. duplicate loadPage() on profile.html)
        this.saveSession(mergedSession, { silent: true });
        return { ok: true, refreshed: true, expired: false, temporary: false, reason: 'refreshed' };
      }

      // Confirmed invalid, expired, or revoked refresh token -> clear session & notify listeners
      if (res.status === 400 || res.status === 401) {
        this.saveSession(null);
        return {
          ok: false,
          expired: true,
          temporary: false,
          reason: 'invalid_refresh_token',
          message: 'Your session has expired. Please sign in again.'
        };
      }

      // Temporary server error (5xx / 429) -> preserve stored session
      return {
        ok: false,
        expired: false,
        temporary: true,
        reason: 'server_error',
        message: 'Authentication service is temporarily unavailable. Please try again in a moment.'
      };
    } catch (e) {
      // Network error / offline -> do not destroy stored session
      return {
        ok: false,
        expired: false,
        temporary: true,
        reason: 'network_error',
        message: 'Unable to reach authentication service due to a temporary network issue. Please try again.'
      };
    }
  }

  /**
   * Ensures a valid, non-expired session before making protected API requests.
   * Delegates to refreshSession(), which enforces the single-flight lock.
   */
  async ensureValidSession() {
    if (!this.session || !this.session.access_token) {
      return { ok: false, expired: false, temporary: false, reason: 'no_session' };
    }
    if (!this.isTokenExpired(60)) {
      return { ok: true, refreshed: false, expired: false, temporary: false, reason: 'valid' };
    }
    return this.refreshSession();
  }

  getCurrentLanguage() {
    if (window.i18n && window.i18n.currentLang) return window.i18n.currentLang;
    const saved = localStorage.getItem('mingalarmate_lang') || 'en';
    return saved === 'zh' ? 'zh-TW' : saved;
  }

  getLocalizedAuthPrompt() {
    if (window.i18n && typeof window.i18n.t === 'function') {
      const translated = window.i18n.t('auth.promptSignIn', '');
      if (translated && translated !== 'auth.promptSignIn') return translated;
    }
    const lang = this.getCurrentLanguage();
    const messages = {
      en: 'Please sign in to continue. You need an account to create events and participate in discussions.',
      'zh-TW': '請先登入才能繼續。您需要登入帳號才能建立活動及參與討論。',
      zh: '請先登入才能繼續。您需要登入帳號才能建立活動及參與討論。',
      my: 'ဆက်လက်လုပ်ဆောင်ရန် အကောင့်ဝင်ပါ။ ပွဲများဖန်တီးရန်နှင့် ဆွေးနွေးမှုများတွင် ပါဝင်ရန် အကောင့်ဝင်ရန် လိုအပ်ပါသည်။'
    };
    return messages[lang] || messages.en;
  }

  /**
   * Guards a protected frontend action.
   * If authenticated, executes immediately. Otherwise opens the Sign In / Register modal
   * with a localized friendly prompt and resumes the action after login.
   */
  requireAuth(onAuthenticated, customMessage = null, defaultTab = 'login') {
    if (this.isAuthenticated()) {
      if (typeof onAuthenticated === 'function') onAuthenticated();
      return true;
    }
    this.openModal({
      message: customMessage || this.getLocalizedAuthPrompt(),
      defaultTab,
      onSuccess: onAuthenticated
    });
    return false;
  }

  getUser() {
    return this.session ? this.session.user : null;
  }

  /**
   * Register a new student account
   */
  async register(email, password, fullName, preferredLanguage = 'en') {
    const url = `${SUPABASE_CONFIG.url}/auth/v1/signup`;
    const res = await fetch(url, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({
        email,
        password,
        data: {
          full_name: fullName,
          preferred_language: preferredLanguage,
          role: 'student',
          university: 'National Chi Nan University (NCNU)'
        }
      })
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.msg || data.error_description || data.message || 'Registration failed');
    }

    if (data.access_token) {
      this.saveSession(data);
    }
    return data;
  }

  /**
   * Log in with Email & Password
   */
  async login(email, password) {
    const url = `${SUPABASE_CONFIG.url}/auth/v1/token?grant_type=password`;
    const res = await fetch(url, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ email, password })
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.error_description || data.msg || 'Invalid email or password');
    }

    this.saveSession(data);
    await this.fetchProfile();
    return data;
  }

  /**
   * Log out and clear session
   */
  async logout() {
    try {
      if (this.isAuthenticated()) {
        await fetch(`${SUPABASE_CONFIG.url}/auth/v1/logout`, {
          method: 'POST',
          headers: this.getHeaders(true)
        });
      }
    } catch (e) {
      console.warn('Logout API error:', e);
    } finally {
      this.saveSession(null);
    }
  }

  /**
   * Fetch user profile from public.profiles
   */
  async fetchProfile(allowRetry = true) {
    if (!this.isAuthenticated()) return null;
    try {
      const user = this.getUser();
      if (!user || !user.id) return null;
      const url = `${SUPABASE_CONFIG.url}/rest/v1/profiles?id=eq.${user.id}&select=*`;
      const res = await fetch(url, {
        method: 'GET',
        headers: this.getHeaders(true)
      });
      if (res.status === 401 && allowRetry) {
        const refreshed = await this.refreshSession();
        if (refreshed.ok) {
          return await this.fetchProfile(false);
        }
        return null;
      }
      if (res.ok) {
        const rows = await res.json();
        if (rows && rows.length > 0) {
          this.userProfile = rows[0];
          this.updateHeaderUI();
          window.dispatchEvent(new CustomEvent('mingalarmate:profile-loaded', {
            detail: { profile: this.userProfile, role: this.userProfile.role || 'student' }
          }));
          return this.userProfile;
        }
      }
    } catch (e) {
      console.warn('Error fetching profile:', e);
    }
    return null;
  }

  /**
   * Update language preference in database
   */
  async updateLanguage(langCode) {
    if (!this.isAuthenticated()) return;
    try {
      const user = this.getUser();
      const url = `${SUPABASE_CONFIG.url}/rest/v1/profiles?id=eq.${user.id}`;
      await fetch(url, {
        method: 'PATCH',
        headers: this.getHeaders(true),
        body: JSON.stringify({
          preferred_language: langCode,
          updated_at: new Date().toISOString()
        })
      });
      if (this.userProfile) {
        this.userProfile.preferred_language = langCode;
      }
      this.updateHeaderUI();
    } catch (e) {
      console.error('Failed to update language preference:', e);
    }
  }

  init() {
    document.addEventListener('DOMContentLoaded', async () => {
      this.injectAuthModal();
      this.updateHeaderUI();
      if (this.isAuthenticated()) {
        const check = await this.ensureValidSession();
        if (check.ok) {
          await this.fetchProfile();
        }
      }
    });
  }

  updateHeaderUI() {
    const navList = document.querySelector('.nav-list');
    if (!navList) return;

    let authItem = document.getElementById('nav-auth-item');
    if (!authItem) {
      authItem = document.createElement('li');
      authItem.id = 'nav-auth-item';
      authItem.style.marginLeft = '0.5rem';
      navList.appendChild(authItem);
    }

    const activeLang = this.getCurrentLanguage();
    const langDropdownHTML = `
      <select id="header-lang-select" aria-label="Select Language" style="padding: 0.28rem 0.5rem; border-radius: var(--radius-sm); border: 1px solid var(--color-border); font-size: 0.8rem; background: var(--color-surface); cursor: pointer; color: var(--color-text);">
        <option value="en" ${activeLang === 'en' ? 'selected' : ''}>English</option>
        <option value="zh-TW" ${activeLang === 'zh-TW' || activeLang === 'zh' ? 'selected' : ''}>繁體中文</option>
        <option value="my" ${activeLang === 'my' ? 'selected' : ''}>မြန်မာ</option>
      </select>
    `;

    if (this.isAuthenticated()) {
      const user = this.getUser();
      const name = (this.userProfile && this.userProfile.full_name) ||
                   (user && user.user_metadata && user.user_metadata.full_name) ||
                   (user && user.email) || 'Student';

      const firstName = name.split(' ')[0];
      const hrefLower = (window.location.href || '').toLowerCase();
      const isNested = hrefLower.includes('/pages/') || hrefLower.includes('\\pages\\') || hrefLower.includes('%2fpages%2f');
      const profileHref = isNested ? 'profile.html' : 'pages/profile.html';
      const avatarUrl = this.userProfile && this.userProfile.avatar_url;
      const avatarMini = avatarUrl
        ? `<img src="${avatarUrl}" alt="" style="width:22px; height:22px; border-radius:50%; object-fit:cover; border:1px solid var(--color-border);">`
        : '👤';

      authItem.innerHTML = `
        <div style="display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap;">
          ${langDropdownHTML}
          <a href="${profileHref}" style="display:inline-flex; align-items:center; gap:5px; font-size: 0.85rem; font-weight: 700; color: var(--color-primary-dark); text-decoration: none; padding: 0.2rem 0.5rem; border-radius: var(--radius-sm); background: var(--color-surface-subtle); border: 1px solid var(--color-border);" title="View My Profile & Activity">${avatarMini} ${firstName}</a>
          <button id="btn-logout" class="btn btn-secondary" data-i18n="nav.signOut" style="padding: 0.3rem 0.65rem; font-size: 0.8rem;">Sign Out</button>
        </div>
      `;

      const logoutBtn = document.getElementById('btn-logout');
      if (logoutBtn) {
        logoutBtn.addEventListener('click', () => this.logout());
      }
    } else {
      authItem.innerHTML = `
        <div style="display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap;">
          ${langDropdownHTML}
          <button id="btn-open-auth" class="btn btn-primary" data-i18n="nav.signIn" style="padding: 0.35rem 0.9rem; font-size: 0.85rem;">
            Sign In
          </button>
        </div>
      `;

      const btnOpen = document.getElementById('btn-open-auth');
      if (btnOpen) {
        btnOpen.addEventListener('click', () => this.openModal());
      }
    }

    const select = document.getElementById('header-lang-select');
    if (select) {
      select.addEventListener('change', (e) => {
        if (window.i18n) {
          window.i18n.setLanguage(e.target.value);
        }
      });
    }

    if (window.i18n) {
      window.i18n.applyTranslations(authItem);
    }
  }

  injectAuthModal() {
    if (document.getElementById('auth-modal-overlay')) return;

    const modalHTML = `
      <div id="auth-modal-overlay" style="display: none; position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background: rgba(0,0,0,0.5); z-index: 9999; align-items: center; justify-content: center; backdrop-filter: blur(4px);">
        <div class="card" style="width: 90%; max-width: 440px; background: #FFF; position: relative; padding: 2rem; box-shadow: var(--shadow-hover); border-radius: var(--radius-lg);">
          <button id="btn-close-auth-modal" style="position: absolute; top: 1rem; right: 1rem; background: none; border: none; font-size: 1.5rem; cursor: pointer; color: var(--color-text-muted);">&times;</button>

          <div style="text-align: center; margin-bottom: 1.25rem;">
            <h3 data-i18n="auth.portalTitle" style="margin-bottom: 0.25rem; color: var(--color-primary-dark);">MingalarMate Portal</h3>
            <p data-i18n="auth.portalSubtitle" style="font-size: 0.85rem; color: var(--color-text-muted); margin: 0;">Connect to your student account & AI Assistant</p>
          </div>

          <div style="display: flex; gap: 1rem; border-bottom: 2px solid var(--color-border); margin-bottom: 1.5rem;">
            <button id="tab-login" data-i18n="auth.tabSignIn" style="background: none; border: none; padding: 0.5rem 0.25rem; font-weight: 700; cursor: pointer; color: var(--color-primary); border-bottom: 2px solid var(--color-primary); margin-bottom: -2px;">Sign In</button>
            <button id="tab-register" data-i18n="auth.tabRegister" style="background: none; border: none; padding: 0.5rem 0.25rem; font-weight: 600; cursor: pointer; color: var(--color-text-muted);">Create Account</button>
          </div>

          <!-- Alert message box -->
          <div id="auth-alert" style="display: none; padding: 0.5rem 0.75rem; border-radius: var(--radius-sm); font-size: 0.85rem; margin-bottom: 1rem;"></div>

          <!-- Login Form -->
          <form id="form-login">
            <div style="margin-bottom: 1rem;">
              <label data-i18n="auth.emailLabel" style="display: block; font-size: 0.85rem; font-weight: 600; margin-bottom: 0.25rem;">Email Address</label>
              <input type="email" id="login-email" required placeholder="student@ncnu.edu.tw" style="width: 100%; padding: 0.6rem; border: 1px solid var(--color-border); border-radius: var(--radius-sm); font-family: inherit;">
            </div>
            <div style="margin-bottom: 1.25rem;">
              <label data-i18n="auth.passwordLabel" style="display: block; font-size: 0.85rem; font-weight: 600; margin-bottom: 0.25rem;">Password</label>
              <input type="password" id="login-password" required placeholder="••••••••" style="width: 100%; padding: 0.6rem; border: 1px solid var(--color-border); border-radius: var(--radius-sm); font-family: inherit;">
            </div>
            <button type="submit" id="btn-submit-login" data-i18n="auth.btnSignIn" class="btn btn-primary" style="width: 100%;">Sign In</button>
          </form>

          <!-- Register Form -->
          <form id="form-register" style="display: none;">
            <div style="margin-bottom: 0.75rem;">
              <label data-i18n="auth.fullNameLabel" style="display: block; font-size: 0.85rem; font-weight: 600; margin-bottom: 0.25rem;">Full Name</label>
              <input type="text" id="reg-name" required placeholder="Aung San" style="width: 100%; padding: 0.6rem; border: 1px solid var(--color-border); border-radius: var(--radius-sm); font-family: inherit;">
            </div>
            <div style="margin-bottom: 0.75rem;">
              <label data-i18n="auth.emailLabel" style="display: block; font-size: 0.85rem; font-weight: 600; margin-bottom: 0.25rem;">Email Address</label>
              <input type="email" id="reg-email" required placeholder="student@ncnu.edu.tw" style="width: 100%; padding: 0.6rem; border: 1px solid var(--color-border); border-radius: var(--radius-sm); font-family: inherit;">
            </div>
            <div style="margin-bottom: 0.75rem;">
              <label data-i18n="auth.passwordLabel" style="display: block; font-size: 0.85rem; font-weight: 600; margin-bottom: 0.25rem;">Password</label>
              <input type="password" id="reg-password" required minlength="6" placeholder="At least 6 characters" style="width: 100%; padding: 0.6rem; border: 1px solid var(--color-border); border-radius: var(--radius-sm); font-family: inherit;">
            </div>
            <div style="margin-bottom: 1.25rem;">
              <label data-i18n="auth.preferredLangLabel" style="display: block; font-size: 0.85rem; font-weight: 600; margin-bottom: 0.25rem;">Preferred Language</label>
              <select id="reg-language" style="width: 100%; padding: 0.6rem; border: 1px solid var(--color-border); border-radius: var(--radius-sm); font-family: inherit; background: #FFF;">
                <option value="en">English (default)</option>
                <option value="my">Burmese (မြန်မာဘာသာ)</option>
                <option value="zh">Traditional Chinese (繁體中文)</option>
              </select>
            </div>
            <button type="submit" id="btn-submit-register" data-i18n="auth.btnRegister" class="btn btn-primary" style="width: 100%;">Create Student Account</button>
          </form>

        </div>
      </div>
    `;

    document.body.insertAdjacentHTML('beforeend', modalHTML);

    const overlay = document.getElementById('auth-modal-overlay');
    const btnClose = document.getElementById('btn-close-auth-modal');
    const tabLogin = document.getElementById('tab-login');
    const tabRegister = document.getElementById('tab-register');
    const formLogin = document.getElementById('form-login');
    const formRegister = document.getElementById('form-register');
    const alertBox = document.getElementById('auth-alert');

    const showAlert = (msg, isError = true) => {
      alertBox.textContent = msg;
      alertBox.style.display = 'block';
      alertBox.style.background = isError ? 'var(--color-warning-bg)' : 'var(--color-info-bg)';
      alertBox.style.color = isError ? 'var(--color-warning-text)' : 'var(--color-info-text)';
      alertBox.style.border = `1px solid ${isError ? 'var(--color-warning-border)' : 'var(--color-info-border)'}`;
    };

    btnClose.addEventListener('click', () => {
      overlay.style.display = 'none';
      this.pendingAction = null;
    });

    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) {
        overlay.style.display = 'none';
        this.pendingAction = null;
      }
    });

    const switchToLogin = (clearAlert = true) => {
      tabLogin.style.color = 'var(--color-primary)';
      tabLogin.style.borderBottom = '2px solid var(--color-primary)';
      tabRegister.style.color = 'var(--color-text-muted)';
      tabRegister.style.borderBottom = 'none';
      formLogin.style.display = 'block';
      formRegister.style.display = 'none';
      if (clearAlert) alertBox.style.display = 'none';
    };

    const switchToRegister = (clearAlert = true) => {
      tabRegister.style.color = 'var(--color-primary)';
      tabRegister.style.borderBottom = '2px solid var(--color-primary)';
      tabLogin.style.color = 'var(--color-text-muted)';
      tabLogin.style.borderBottom = 'none';
      formRegister.style.display = 'block';
      formLogin.style.display = 'none';
      if (clearAlert) alertBox.style.display = 'none';
    };

    this._switchToLogin = switchToLogin;
    this._switchToRegister = switchToRegister;
    this._showAlert = showAlert;

    tabLogin.addEventListener('click', () => switchToLogin(false));
    tabRegister.addEventListener('click', () => switchToRegister(false));

    formLogin.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = document.getElementById('btn-submit-login');
      btn.disabled = true;
      btn.textContent = 'Signing in...';
      const email = document.getElementById('login-email').value.trim();
      const password = document.getElementById('login-password').value;
      try {
        await this.login(email, password);
        overlay.style.display = 'none';
        alertBox.style.display = 'none';
        formLogin.reset();
        const callback = this.pendingAction;
        this.pendingAction = null;
        if (typeof callback === 'function') {
          setTimeout(() => callback(), 100);
        }
      } catch (err) {
        showAlert(err.message, true);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Sign In';
      }
    });

    formRegister.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = document.getElementById('btn-submit-register');
      btn.disabled = true;
      btn.textContent = 'Creating account...';
      const name = document.getElementById('reg-name').value.trim();
      const email = document.getElementById('reg-email').value.trim();
      const password = document.getElementById('reg-password').value;
      const lang = document.getElementById('reg-language').value;
      try {
        const regData = await this.register(email, password, name, lang);
        if (regData && regData.access_token) {
          overlay.style.display = 'none';
          alertBox.style.display = 'none';
          formRegister.reset();
          const callback = this.pendingAction;
          this.pendingAction = null;
          if (typeof callback === 'function') {
            setTimeout(() => callback(), 100);
          }
        } else {
          showAlert('Registration successful! Check your confirmation email if required, or sign in now.', false);
          setTimeout(() => {
            switchToLogin(false);
          }, 1800);
        }
      } catch (err) {
        showAlert(err.message, true);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Create Student Account';
      }
    });
  }

  openModal(options = {}) {
    const overlay = document.getElementById('auth-modal-overlay');
    const alertBox = document.getElementById('auth-alert');
    if (!overlay) return;

    this.pendingAction = typeof options.onSuccess === 'function' ? options.onSuccess : null;

    if (options.defaultTab === 'register' && this._switchToRegister) {
      this._switchToRegister(true);
    } else if (this._switchToLogin) {
      this._switchToLogin(true);
    }

    if (options.message && this._showAlert) {
      this._showAlert(options.message, false);
    } else if (alertBox) {
      alertBox.style.display = 'none';
    }

    overlay.style.display = 'flex';
  }
}

// Global initialization
window.authManager = new AuthManager();
