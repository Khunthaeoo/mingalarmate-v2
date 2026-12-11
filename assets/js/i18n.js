/**
 * MingalarMate — Standardized Trilingual Localization Engine (i18n v2.0)
 * Standardized codes: 'en' (English), 'my' (Burmese Unicode), 'zh-TW' (Taiwan Traditional Chinese).
 * Loads UTF-8 dictionaries from /locales/{lang}.json with guaranteed English fallback.
 */

const SUPPORTED_LANGS = ['en', 'zh-TW', 'my'];
const LANG_STORAGE_KEY = 'mingalarmate_lang';

class I18nManager {
  constructor() {
    this.dictionaries = {};
    this.currentLang = this.getInitialLanguage();
    this.readyPromise = null;
    this.init();
  }

  normalizeLang(code) {
    if (!code) return 'en';
    const raw = String(code).trim();
    if (raw === 'zh' || raw.toLowerCase() === 'zh-tw' || raw.toLowerCase() === 'zh_tw') return 'zh-TW';
    if (raw === 'my' || raw.toLowerCase().startsWith('my-')) return 'my';
    if (raw === 'en' || raw.toLowerCase().startsWith('en-')) return 'en';
    return 'en';
  }

  toDbLang(code) {
    const norm = this.normalizeLang(code);
    // Supabase public.profiles.preferred_language CHECK constraint uses ('en', 'my', 'zh')
    return norm === 'zh-TW' ? 'zh' : norm;
  }

  getInitialLanguage() {
    try {
      const saved = localStorage.getItem(LANG_STORAGE_KEY);
      if (saved) return this.normalizeLang(saved);
    } catch (e) {}
    return 'en';
  }

  getLocaleBasePath() {
    const href = (window.location.href || '').toLowerCase();
    const path = (window.location.pathname || '').toLowerCase();
    const isNested = href.includes('/pages/') || href.includes('\\pages\\') || href.includes('%2fpages%2f') ||
                     path.includes('/pages/') || path.includes('\\pages\\');
    return isNested ? '../locales' : 'locales';
  }

  async loadLocale(lang) {
    const norm = this.normalizeLang(lang);
    if (this.dictionaries[norm]) return this.dictionaries[norm];

    const url = `${this.getLocaleBasePath()}/${norm}.json?v=2.3`;
    try {
      const res = await fetch(url);
      if (res.ok) {
        const data = await res.json();
        this.dictionaries[norm] = data;
        return data;
      }
    } catch (e) {
      console.warn(`[i18n] Could not fetch ${url}:`, e);
    }
    return this.dictionaries[norm] || {};
  }

  async ensureLoaded(lang = this.currentLang) {
    const norm = this.normalizeLang(lang);
    await Promise.all([
      this.loadLocale('en'),
      norm !== 'en' ? this.loadLocale(norm) : Promise.resolve()
    ]);
  }

  /**
   * Look up a translation key with guaranteed English fallback (zero missing-key errors).
   */
  t(key, fallbackText = null) {
    const active = this.dictionaries[this.currentLang] || {};
    const en = this.dictionaries['en'] || {};
    if (Object.prototype.hasOwnProperty.call(active, key) && active[key]) {
      return active[key];
    }
    if (Object.prototype.hasOwnProperty.call(en, key) && en[key]) {
      return en[key];
    }
    return fallbackText !== null ? fallbackText : key;
  }

  async setLanguage(lang, options = {}) {
    const norm = this.normalizeLang(lang);
    const { syncProfile = true } = options;

    this.currentLang = norm;
    try {
      localStorage.setItem(LANG_STORAGE_KEY, norm);
    } catch (e) {}

    await this.ensureLoaded(norm);
    this.applyTranslations();
    this.syncLanguageControls();

    // Persist to signed-in user's Supabase profile if enabled
    if (syncProfile && window.authManager && window.authManager.isAuthenticated()) {
      const dbLang = this.toDbLang(norm);
      const currentProfileLang = window.authManager.userProfile && window.authManager.userProfile.preferred_language;
      if (currentProfileLang !== dbLang) {
        window.authManager.updateLanguage(dbLang);
      }
    }

    // Sync AI Chat widget language
    if (window.aiChatWidget && typeof window.aiChatWidget.setLanguage === 'function') {
      window.aiChatWidget.setLanguage(norm, false);
    }

    window.dispatchEvent(new CustomEvent('mingalarmate:languageChanged', {
      detail: { language: norm }
    }));
  }

  syncLanguageControls() {
    // Header dropdown selector
    const headerSelect = document.getElementById('header-lang-select');
    if (headerSelect && headerSelect.value !== this.currentLang) {
      headerSelect.value = this.currentLang;
    }

    // Sidebar language buttons
    document.querySelectorAll('.sidebar-lang-btn').forEach(btn => {
      const btnLang = this.normalizeLang(btn.getAttribute('data-lang'));
      const isActive = btnLang === this.currentLang;
      btn.classList.toggle('active', isActive);
      btn.style.background = isActive ? 'var(--color-primary, #C85A32)' : '#FFFFFF';
      btn.style.color = isActive ? '#FFFFFF' : 'var(--color-text, #262320)';
      btn.style.borderColor = isActive ? 'var(--color-primary, #C85A32)' : 'var(--color-border, #E5DFD7)';
      btn.style.fontWeight = isActive ? '700' : '500';
    });

    // AI Chat language buttons
    document.querySelectorAll('.ai-lang-btn').forEach(btn => {
      const btnLang = this.normalizeLang(btn.getAttribute('data-lang'));
      const isActive = btnLang === this.currentLang;
      btn.classList.toggle('active', isActive);
      btn.style.background = isActive ? 'var(--color-primary, #C85A32)' : '#FFFFFF';
      btn.style.color = isActive ? '#FFFFFF' : 'var(--color-text, #262320)';
      btn.style.borderColor = isActive ? 'var(--color-primary, #C85A32)' : 'var(--color-border, #E5DFD7)';
    });
  }

  applyTranslations(root = document) {
    // Update html lang attribute for proper Burmese & Traditional Chinese font rendering
    document.documentElement.lang = this.currentLang;

    root.querySelectorAll('[data-i18n]').forEach((el) => {
      const key = el.getAttribute('data-i18n');
      const val = this.t(key, null);
      if (val && val !== key) {
        if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
          el.placeholder = val;
        } else {
          el.textContent = val;
        }
      }
    });

    root.querySelectorAll('[data-i18n-placeholder]').forEach((el) => {
      const key = el.getAttribute('data-i18n-placeholder');
      const val = this.t(key, null);
      if (val && val !== key) el.placeholder = val;
    });

    root.querySelectorAll('[data-i18n-title]').forEach((el) => {
      const key = el.getAttribute('data-i18n-title');
      const val = this.t(key, null);
      if (val && val !== key) el.title = val;
    });

    root.querySelectorAll('[data-i18n-aria]').forEach((el) => {
      const key = el.getAttribute('data-i18n-aria');
      const val = this.t(key, null);
      if (val && val !== key) el.setAttribute('aria-label', val);
    });

    this.syncLanguageControls();
  }

  init() {
    document.documentElement.lang = this.currentLang;

    const boot = async () => {
      this.readyPromise = this.ensureLoaded(this.currentLang);
      await this.readyPromise;
      this.applyTranslations();
    };

    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', boot);
    } else {
      boot();
    }

    // Restore user's saved profile language preference when signed in on another device
    window.addEventListener('mingalarmate:profile-loaded', (e) => {
      const prof = e.detail && e.detail.profile;
      if (prof && prof.preferred_language) {
        const profLang = this.normalizeLang(prof.preferred_language);
        if (profLang !== this.currentLang) {
          this.setLanguage(profLang, { syncProfile: false });
        }
      }
    });
  }
}

// Global initialization
window.i18n = new I18nManager();
