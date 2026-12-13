/**
 * MingalarMate — Shared Vanilla JavaScript
 * Version 2.1 (Mobile Navigation, Sidebar Drawer, Footer Contact & Feedback)
 */

// =============================================================================
// API BASE URL CONFIGURATION (Local Development vs. Production Render Backend)
// =============================================================================
// After deploying your FastAPI Web Service on Render, paste its HTTPS URL
// (ending with /api) into PRODUCTION_API_BASE_URL below, for example:
//   const PRODUCTION_API_BASE_URL = 'https://your-render-service.onrender.com/api';
// Leave empty ('') until your real Render backend URL is created.
const LOCAL_API_BASE_URL = 'http://127.0.0.1:8000/api';
const PRODUCTION_API_BASE_URL = 'https://mingalarmate-api-286980549262.asia-east1.run.app/api';

(function initApiBaseUrl() {
  const host = (window.location.hostname || '').toLowerCase();
  const isLocal = host === 'localhost' || host === '127.0.0.1' || host === '' || window.location.protocol === 'file:';
  if (!window.MINGALARMATE_API_URL) {
    if (isLocal) {
      window.MINGALARMATE_API_URL = LOCAL_API_BASE_URL;
    } else if (PRODUCTION_API_BASE_URL) {
      window.MINGALARMATE_API_URL = PRODUCTION_API_BASE_URL.replace(/\/+$/, '');
    } else {
      const saved = localStorage.getItem('mingalarmate_api_url');
      window.MINGALARMATE_API_URL = saved ? saved.replace(/\/+$/, '') : '';
    }
  }
})();

// =============================================================================
// OFFICIAL CONTACT CONFIGURATION
// =============================================================================
const SITE_CONTACT_CONFIG = {
  email: window.MINGALARMATE_CONTACT_EMAIL || 's113321056@mail1.ncnu.edu.tw',
  welcomeMessage: 'Have a question, correction, or suggestion? Reach out directly by email or send us feedback below — we welcome input from Myanmar and international students in Taiwan.'
};

function bootMingalarMate() {
  try { initMobileNavigation(); } catch (e) { console.error('[Nav]', e); }
  try { initSidebarDrawer(); } catch (e) { console.error('[Sidebar]', e); }
  try { initFooterContactAndFeedback(); } catch (e) { console.error('[Footer]', e); }
  try { initCurrentYear(); } catch (e) { console.error('[Year]', e); }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', bootMingalarMate);
} else {
  bootMingalarMate();
}

/**
 * Mobile Navigation Toggle (Header)
 */
function initMobileNavigation() {
  const navToggle = document.querySelector('.nav-toggle');
  const siteNav = document.querySelector('.site-nav');

  if (!navToggle || !siteNav) return;

  navToggle.addEventListener('click', () => {
    const isExpanded = navToggle.getAttribute('aria-expanded') === 'true';
    setNavState(!isExpanded);
  });

  const navLinks = siteNav.querySelectorAll('.nav-link');
  navLinks.forEach((link) => {
    link.addEventListener('click', () => {
      if (window.innerWidth <= 768) {
        setNavState(false);
      }
    });
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && navToggle.getAttribute('aria-expanded') === 'true') {
      setNavState(false);
      navToggle.focus();
    }
  });

  window.addEventListener('resize', () => {
    if (window.innerWidth > 768 && navToggle.getAttribute('aria-expanded') === 'true') {
      setNavState(false);
    }
  });

  function setNavState(isOpen) {
    navToggle.setAttribute('aria-expanded', String(isOpen));
    if (isOpen) {
      siteNav.classList.add('is-open');
    } else {
      siteNav.classList.remove('is-open');
    }
  }
}

/**
 * Unified Sidebar Navigation Drawer
 * Dynamically builds and injects the sidebar with all platform tabs.
 */
function initSidebarDrawer() {
  if (document.getElementById('site-sidebar-drawer')) return;

  // Robust nested page detection for both file:/// and http(s):// protocols
  const currentHref = (window.location.href || '').toLowerCase();
  const currentPath = (window.location.pathname || '').toLowerCase();
  const isNestedPage = currentHref.includes('/pages/') || 
                       currentHref.includes('\\pages\\') || 
                       currentHref.includes('%2fpages%2f') ||
                       currentPath.includes('/pages/') || 
                       currentPath.includes('\\pages\\');

  // Proper relative link helpers
  const homeLink = isNestedPage ? '../index.html' : 'index.html';
  const pageLink = (filename) => isNestedPage ? filename : `pages/${filename}`;
  const logoSrc = isNestedPage ? '../assets/images/logo.svg' : 'assets/images/logo.svg';
  const isAdminPage = currentPath.includes('admin.html');
  const activeTabParam = new URLSearchParams(window.location.search).get('tab') || '';
  const contactHref = isAdminPage ? `${homeLink}#site-contact-feedback-section` : '#site-contact-feedback-section';

  const sidebarHTML = `
    <!-- Sidebar Overlay Backing -->
    <div id="site-sidebar-overlay" class="sidebar-overlay"></div>

    <!-- Sidebar Drawer Window -->
    <aside id="site-sidebar-drawer" class="site-sidebar" aria-label="Sidebar navigation drawer">
      <div class="sidebar-header">
        <div style="display: flex; align-items: center; gap: 8px;">
          <img src="${logoSrc}" alt="" width="28" height="28">
          <span style="font-weight: 800; font-size: 1.05rem; color: var(--color-primary-dark);">MingalarMate</span>
        </div>
        <button id="sidebar-close-btn" class="sidebar-close-btn" aria-label="Close sidebar navigation">&times;</button>
      </div>

      <nav class="sidebar-nav-group">
        <!-- Section 1: Community & Campus -->
        <div class="sidebar-group-label" data-i18n="sidebar.community">Community & Campus</div>
        <a href="${pageLink('information-center.html')}" class="sidebar-link ${currentPath.includes('information-center.html') ? 'active' : ''}">
          <span class="sidebar-link-icon">📚</span>
          <span data-i18n="sidebar.infoCenter">Information Center</span>
        </a>
        <a href="${pageLink('student-experiences.html')}" class="sidebar-link ${currentPath.includes('student-experiences.html') || currentPath.includes('experience-detail.html') || currentPath.includes('submit-experience.html') ? 'active' : ''}">
          <span class="sidebar-link-icon">✍️</span>
          <span data-i18n="sidebar.experiences">Student Experiences</span>
        </a>
        <a href="${pageLink('community-forum.html')}" class="sidebar-link ${currentPath.includes('community-forum.html') ? 'active' : ''}">
          <span class="sidebar-link-icon">💬</span>
          <span data-i18n="sidebar.forum">Community Forum</span>
        </a>
        <a href="${pageLink('events.html')}" class="sidebar-link ${currentPath.includes('events.html') ? 'active' : ''}">
          <span class="sidebar-link-icon">📅</span>
          <span data-i18n="sidebar.events">Campus Events</span>
        </a>

        <!-- Section 2: Account -->
        <div class="sidebar-group-label" data-i18n="sidebar.account">Account</div>
        <!-- Guest options -->
        <button type="button" id="sidebar-btn-login" class="sidebar-link sidebar-guest-only" style="width: 100%; background: none; border: none; text-align: left; cursor: pointer; font-family: inherit;">
          <span class="sidebar-link-icon">🔑</span>
          <span data-i18n="nav.signIn">Sign In</span>
        </button>
        <button type="button" id="sidebar-btn-register" class="sidebar-link sidebar-guest-only" style="width: 100%; background: none; border: none; text-align: left; cursor: pointer; font-family: inherit;">
          <span class="sidebar-link-icon">✨</span>
          <span data-i18n="nav.register">Create Account</span>
        </button>
        <!-- Signed-in Student & Admin options -->
        <a href="${pageLink('profile.html')}" class="sidebar-link sidebar-auth-only ${currentPath.includes('profile.html') && window.location.hash !== '#my-activity-section' ? 'active' : ''}" style="display: none;">
          <span class="sidebar-link-icon">👤</span>
          <span data-i18n="sidebar.myProfile">My Profile</span>
        </a>
        <a href="${pageLink('profile.html')}#my-activity-section" class="sidebar-link sidebar-auth-only ${currentPath.includes('profile.html') && window.location.hash === '#my-activity-section' ? 'active' : ''}" style="display: none;">
          <span class="sidebar-link-icon">📊</span>
          <span data-i18n="sidebar.myActivity">My Activity</span>
        </a>
        <a href="${pageLink('my-experiences.html')}" class="sidebar-link sidebar-auth-only ${currentPath.includes('my-experiences.html') ? 'active' : ''}" style="display: none;">
          <span class="sidebar-link-icon">📝</span>
          <span data-i18n="sidebar.myExperiences">My Experiences</span>
        </a>

        <!-- Section 3: Administration (Strictly Admin Only) -->
        <div class="sidebar-admin-only" style="display: none;">
          <div class="sidebar-group-label" data-i18n="sidebar.adminSection">Administration</div>
          <a href="${pageLink('admin.html')}" class="sidebar-link ${isAdminPage && !activeTabParam ? 'active' : ''}">
            <span class="sidebar-link-icon">⚙️</span>
            <span data-i18n="sidebar.adminDashboard">Admin Dashboard</span>
          </a>
          <a href="${pageLink('admin.html')}?tab=tab-users" class="sidebar-link ${isAdminPage && activeTabParam === 'tab-users' ? 'active' : ''}">
            <span class="sidebar-link-icon">👥</span>
            <span data-i18n="sidebar.userManagement">User Management</span>
          </a>
          <a href="${pageLink('admin.html')}?tab=tab-events" class="sidebar-link ${isAdminPage && activeTabParam === 'tab-events' ? 'active' : ''}">
            <span class="sidebar-link-icon">📅</span>
            <span data-i18n="sidebar.eventManagement">Event Management</span>
          </a>
          <a href="${pageLink('admin.html')}?tab=tab-pdf" class="sidebar-link ${isAdminPage && activeTabParam === 'tab-pdf' ? 'active' : ''}">
            <span class="sidebar-link-icon">📚</span>
            <span data-i18n="sidebar.knowledgeBase">Knowledge Base Management</span>
          </a>
          <a href="${pageLink('admin.html')}?tab=tab-articles" class="sidebar-link ${isAdminPage && activeTabParam === 'tab-articles' ? 'active' : ''}">
            <span class="sidebar-link-icon">📝</span>
            <span data-i18n="sidebar.articleManagement">Article Management</span>
          </a>
          <a href="${pageLink('admin.html')}?tab=tab-feedback" class="sidebar-link ${isAdminPage && activeTabParam === 'tab-feedback' ? 'active' : ''}">
            <span class="sidebar-link-icon">💬</span>
            <span data-i18n="sidebar.feedbackManagement">Feedback Management</span>
          </a>
          <a href="${pageLink('admin.html')}?tab=tab-experiences" class="sidebar-link ${isAdminPage && activeTabParam === 'tab-experiences' ? 'active' : ''}">
            <span class="sidebar-link-icon">✍️</span>
            <span data-i18n="sidebar.experienceManagement">Student Experience Management</span>
          </a>
        </div>

        <!-- Section 4: Other -->
        <div class="sidebar-group-label" data-i18n="sidebar.other">Other</div>
        <a href="${contactHref}" id="sidebar-link-contact" class="sidebar-link">
          <span class="sidebar-link-icon">📬</span>
          <span data-i18n="sidebar.contactUs">Contact Us</span>
        </a>
        <button type="button" id="sidebar-btn-signout" class="sidebar-link sidebar-auth-only" style="display: none; width: 100%; background: none; border: none; text-align: left; cursor: pointer; font-family: inherit; color: #C62828;">
          <span class="sidebar-link-icon">🚪</span>
          <span data-i18n="sidebar.signOut">Sign Out</span>
        </button>
      </nav>

      <div class="sidebar-footer">
        <div style="font-weight: 700; margin-bottom: 6px; font-size: 0.78rem;" data-i18n="sidebar.language">Language</div>
        <div style="display: flex; gap: 4px; flex-wrap: wrap;">
          <button class="sidebar-lang-btn" data-lang="en" style="padding: 3px 8px; border-radius: 4px; border: 1px solid var(--color-border); font-size: 0.75rem; cursor: pointer; background: #FFF;">English</button>
          <button class="sidebar-lang-btn" data-lang="zh-TW" style="padding: 3px 8px; border-radius: 4px; border: 1px solid var(--color-border); font-size: 0.75rem; cursor: pointer; background: #FFF;">繁體中文</button>
          <button class="sidebar-lang-btn" data-lang="my" style="padding: 3px 8px; border-radius: 4px; border: 1px solid var(--color-border); font-size: 0.75rem; cursor: pointer; background: #FFF;">မြန်မာ</button>
        </div>
      </div>
    </aside>
  `;

  document.body.insertAdjacentHTML('afterbegin', sidebarHTML);

  // Inject Sidebar Toggle Button into Header
  const headerContainer = document.querySelector('.header-container');
  if (headerContainer && !document.getElementById('btn-open-sidebar')) {
    const toggleBtn = document.createElement('button');
    toggleBtn.id = 'btn-open-sidebar';
    toggleBtn.className = 'sidebar-toggle';
    toggleBtn.setAttribute('aria-label', 'Open navigation sidebar');
    toggleBtn.innerHTML = `
      <span style="font-size: 1.15rem; line-height: 1;">☰</span>
      <span data-i18n="nav.menu">Menu</span>
    `;

    headerContainer.insertBefore(toggleBtn, headerContainer.firstChild);

    const drawer = document.getElementById('site-sidebar-drawer');
    const overlay = document.getElementById('site-sidebar-overlay');
    const closeBtn = document.getElementById('sidebar-close-btn');

    const openDrawer = () => {
      drawer.classList.add('active');
      overlay.classList.add('active');
      updateSidebarRoleVisibility();
    };

    const closeDrawer = () => {
      drawer.classList.remove('active');
      overlay.classList.remove('active');
    };

    toggleBtn.addEventListener('click', openDrawer);
    closeBtn.addEventListener('click', closeDrawer);
    overlay.addEventListener('click', closeDrawer);

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && drawer.classList.contains('active')) {
        closeDrawer();
      }
    });

    // Contact Us smooth scroll when already on a public page
    const contactLink = document.getElementById('sidebar-link-contact');
    if (contactLink && !isAdminPage) {
      contactLink.addEventListener('click', (e) => {
        const target = document.getElementById('site-contact-feedback-section');
        if (target) {
          e.preventDefault();
          closeDrawer();
          target.scrollIntoView({ behavior: 'smooth' });
        }
      });
    }

    // Sidebar Guest Auth Buttons
    document.getElementById('sidebar-btn-login')?.addEventListener('click', () => {
      closeDrawer();
      if (window.authManager) window.authManager.openModal({ defaultTab: 'login' });
    });

    document.getElementById('sidebar-btn-register')?.addEventListener('click', () => {
      closeDrawer();
      if (window.authManager) window.authManager.openModal({ defaultTab: 'register' });
    });

    // Sidebar Sign Out Button
    document.getElementById('sidebar-btn-signout')?.addEventListener('click', async () => {
      closeDrawer();
      if (window.authManager) await window.authManager.logout();
      updateSidebarRoleVisibility();
    });

    // Language switcher buttons in sidebar
    document.querySelectorAll('.sidebar-lang-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const lang = btn.getAttribute('data-lang');
        if (window.i18n) {
          window.i18n.setLanguage(lang);
        }
      });
    });

    // Apply initial role-based visibility and keep synced with auth/profile changes
    updateSidebarRoleVisibility();
    window.addEventListener('mingalarmate:auth-changed', updateSidebarRoleVisibility);
    window.addEventListener('mingalarmate:profile-loaded', updateSidebarRoleVisibility);
    setTimeout(updateSidebarRoleVisibility, 300);
  }
}

/**
 * Role-Based Sidebar Visibility Controller
 * - Guests: Community & Campus + Login/Register + Contact Us
 * - Signed-in Students: Community & Campus + My Profile/My Activity + Contact Us + Sign Out (NO Admin links)
 * - Administrators: All Student items + Administration section
 */
function updateSidebarRoleVisibility() {
  const isAuth = !!(window.authManager && window.authManager.isAuthenticated());
  const role = (window.authManager && window.authManager.userProfile && window.authManager.userProfile.role) || 'student';
  const isAdmin = isAuth && role === 'admin';

  document.querySelectorAll('.sidebar-guest-only').forEach(el => {
    el.style.display = isAuth ? 'none' : 'flex';
  });

  document.querySelectorAll('.sidebar-auth-only').forEach(el => {
    el.style.display = isAuth ? 'flex' : 'none';
  });

  document.querySelectorAll('.sidebar-admin-only').forEach(el => {
    el.style.display = isAdmin ? 'block' : 'none';
  });
}

/**
 * Shared Footer Contact Us & Feedback Form
 * Injects once into the existing .site-footer on all public pages (no duplicate footers).
 */
function initFooterContactAndFeedback() {
  const footerContainer = document.querySelector('.site-footer .container');
  if (!footerContainer || document.getElementById('site-contact-feedback-section')) return;

  // Keep admin console footer compact
  const pathLower = (window.location.pathname || '').toLowerCase();
  if (pathLower.endsWith('/admin.html') || pathLower.endsWith('admin.html')) return;

  const email = SITE_CONTACT_CONFIG.email;
  const sectionHTML = `
    <section id="site-contact-feedback-section" class="footer-contact-feedback" aria-label="Contact Us and Feedback">
      <div class="footer-cf-grid">
        <!-- Contact Us Column -->
        <div class="footer-contact-box">
          <h4 class="footer-heading" style="margin-bottom: 0.5rem;">📬 <span data-i18n="footer.contactHeading">Contact Us</span></h4>
          <p class="footer-cf-desc">${SITE_CONTACT_CONFIG.welcomeMessage}</p>
          <div class="footer-contact-email-card">
            <span class="footer-contact-label" data-i18n="footer.officialEmailLabel">Official Contact Email</span>
            <a href="mailto:${email}" class="footer-mailto-link" id="site-contact-mailto">${email}</a>
          </div>
          <p class="footer-cf-note">
            Independent student information project — for official visa, scholarship, or work permit rulings, always verify with Taiwan government agencies or your university OIA.
          </p>
        </div>

        <!-- Feedback Form Column -->
        <div class="footer-feedback-box">
          <h4 class="footer-heading" style="margin-bottom: 0.5rem;">💬 <span data-i18n="footer.feedbackHeading">Send Us Feedback</span></h4>
          <form id="site-feedback-form" novalidate>
            <div class="footer-fb-row">
              <div class="footer-fb-field">
                <label for="site-fb-name" data-i18n="footer.fbName">Name (Optional)</label>
                <input type="text" id="site-fb-name" maxlength="120" data-i18n-placeholder="footer.fbNamePlaceholder" placeholder="Your name">
              </div>
              <div class="footer-fb-field">
                <label for="site-fb-email" data-i18n="footer.fbEmail">Email (Optional)</label>
                <input type="email" id="site-fb-email" maxlength="200" data-i18n-placeholder="footer.fbEmailPlaceholder" placeholder="you@example.com">
              </div>
            </div>

            <div class="footer-fb-field" style="margin-bottom: 0.6rem;">
              <label for="site-fb-category" data-i18n="footer.fbCategory">Feedback Category</label>
              <select id="site-fb-category" required>
                <option value="suggestion" data-i18n="footer.fbCatSuggestion">Suggestion</option>
                <option value="bug_report" data-i18n="footer.fbCatBug">Bug Report</option>
                <option value="general" selected data-i18n="footer.fbCatGeneral">General Feedback</option>
                <option value="other" data-i18n="footer.fbCatOther">Other</option>
              </select>
            </div>

            <div class="footer-fb-field" style="margin-bottom: 0.65rem;">
              <label for="site-fb-message"><span data-i18n="footer.fbMessage">Message</span> <span aria-hidden="true">*</span></label>
              <textarea id="site-fb-message" rows="3" required maxlength="4000" data-i18n-placeholder="footer.fbMessagePlaceholder" placeholder="Share a suggestion, report an issue, or let us know how we can improve MingalarMate..."></textarea>
            </div>

            <div id="site-fb-alert" class="footer-fb-alert" role="status" aria-live="polite" style="display: none;"></div>

            <button type="submit" id="site-fb-submit" class="btn btn-primary footer-fb-submit-btn" data-i18n="footer.fbSubmit">
              Submit Feedback
            </button>
          </form>
        </div>
      </div>
    </section>
  `;

  const footerBottom = footerContainer.querySelector('.footer-bottom');
  if (footerBottom) {
    footerBottom.insertAdjacentHTML('beforebegin', sectionHTML);
  } else {
    footerContainer.insertAdjacentHTML('beforeend', sectionHTML);
  }

  if (window.i18n) {
    window.i18n.applyTranslations(document.getElementById('site-contact-feedback-section'));
  }

  // Bind Feedback Form Submission
  const form = document.getElementById('site-feedback-form');
  const nameInput = document.getElementById('site-fb-name');
  const emailInput = document.getElementById('site-fb-email');
  const catInput = document.getElementById('site-fb-category');
  const msgInput = document.getElementById('site-fb-message');
  const submitBtn = document.getElementById('site-fb-submit');
  const alertBox = document.getElementById('site-fb-alert');

  let isSubmitting = false;

  const showFbAlert = (text, isError = false) => {
    if (!alertBox) return;
    alertBox.textContent = text;
    alertBox.className = `footer-fb-alert ${isError ? 'is-error' : 'is-success'}`;
    alertBox.style.display = 'block';
  };

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (isSubmitting) return;

    const message = msgInput.value.trim();
    const name = nameInput.value.trim();
    const emailVal = emailInput.value.trim();
    const category = catInput.value;

    if (message.length < 3) {
      showFbAlert('Please enter a feedback message (at least 3 characters).', true);
      msgInput.focus();
      return;
    }

    if (emailVal && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(emailVal)) {
      showFbAlert('Please enter a valid email address, or leave the email field blank.', true);
      emailInput.focus();
      return;
    }

    isSubmitting = true;
    submitBtn.disabled = true;
    submitBtn.textContent = 'Submitting...';
    alertBox.style.display = 'none';

    const apiBase = (window.MINGALARMATE_API_URL || '').replace(/\/+$/, '');
    if (!apiBase) {
      setStatus('Backend API URL is not configured for this environment yet.', false);
      return;
    }
    const headers = { 'Content-Type': 'application/json' };
    if (window.authManager && typeof window.authManager.getAccessToken === 'function') {
      const token = window.authManager.getAccessToken();
      if (token) headers['Authorization'] = `Bearer ${token}`;
    }

    try {
      const res = await fetch(`${apiBase}/feedback`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          name: name || null,
          email: emailVal || null,
          category,
          message
        })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || `Submission failed (HTTP ${res.status}).`);
      }

      showFbAlert('✅ ' + (data.message || 'Thank you! Your feedback has been received.'), false);
      form.reset();
    } catch (err) {
      showFbAlert('⚠️ ' + (err.message || 'Could not submit feedback right now. Please try again later.'), true);
    } finally {
      isSubmitting = false;
      submitBtn.disabled = false;
      submitBtn.textContent = 'Submit Feedback';
    }
  });
}

/**
 * Current Year for Footer
 */
function initCurrentYear() {
  const yearElement = document.getElementById('current-year');
  if (yearElement) {
    yearElement.textContent = new Date().getFullYear();
  }
}
