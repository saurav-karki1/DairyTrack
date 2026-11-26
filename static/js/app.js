/**
 * app.js — DairyTrack Main Application JavaScript
 *
 * Responsibilities:
 *   - Sidebar collapse/expand (desktop)
 *   - Sidebar off-canvas drawer (mobile/tablet)
 *   - Profile dropdown toggle
 *   - Active nav item detection by current URL path
 *
 * No business logic. No fake authentication. No backend calls.
 */

(function () {
  'use strict';

  // -----------------------------------------------------------------------
  // ELEMENT REFERENCES
  // -----------------------------------------------------------------------
  var sidebar       = document.getElementById('sidebar');
  var mainWrapper   = document.getElementById('mainWrapper');
  var collapseBtn   = document.getElementById('sidebarCollapseBtn');
  var topnavToggle  = document.getElementById('topnavToggle');
  var overlay       = document.getElementById('sidebarOverlay');
  var profileBtn    = document.getElementById('profileBtn');
  var profileMenu   = document.getElementById('profileMenu');

  // -----------------------------------------------------------------------
  // HELPERS
  // -----------------------------------------------------------------------
  var STORAGE_KEY = 'dt_sidebar_collapsed';
  var isMobile    = function () { return window.innerWidth <= 900; };

  // -----------------------------------------------------------------------
  // DESKTOP SIDEBAR: COLLAPSE / EXPAND
  // Persists state to localStorage so it survives page navigation.
  // -----------------------------------------------------------------------
  function setCollapsed(collapsed) {
    if (collapsed) {
      document.body.classList.add('sidebar-collapsed');
      if (collapseBtn) {
        collapseBtn.setAttribute('aria-label', 'Expand sidebar');
        collapseBtn.setAttribute('title', 'Expand sidebar');
      }
      localStorage.setItem(STORAGE_KEY, '1');
    } else {
      document.body.classList.remove('sidebar-collapsed');
      if (collapseBtn) {
        collapseBtn.setAttribute('aria-label', 'Collapse sidebar');
        collapseBtn.setAttribute('title', 'Collapse sidebar');
      }
      localStorage.setItem(STORAGE_KEY, '0');
    }
  }

  function restoreCollapseState() {
    // Only apply persisted state on desktop
    if (!isMobile() && localStorage.getItem(STORAGE_KEY) === '1') {
      setCollapsed(true);
    }
  }

  if (collapseBtn) {
    collapseBtn.addEventListener('click', function () {
      setCollapsed(!document.body.classList.contains('sidebar-collapsed'));
    });
  }

  // -----------------------------------------------------------------------
  // MOBILE SIDEBAR: OFF-CANVAS DRAWER
  // Triggered by the topnav hamburger button on tablet / mobile viewports.
  // -----------------------------------------------------------------------
  function openMobileSidebar() {
    if (!sidebar || !overlay) return;
    sidebar.classList.add('mobile-open');
    overlay.classList.add('active');
    overlay.removeAttribute('aria-hidden');
    if (topnavToggle) topnavToggle.setAttribute('aria-expanded', 'true');
    document.body.style.overflow = 'hidden'; // prevent background scroll
  }

  function closeMobileSidebar() {
    if (!sidebar || !overlay) return;
    sidebar.classList.remove('mobile-open');
    overlay.classList.remove('active');
    overlay.setAttribute('aria-hidden', 'true');
    if (topnavToggle) topnavToggle.setAttribute('aria-expanded', 'false');
    document.body.style.overflow = '';
  }

  if (topnavToggle) {
    topnavToggle.addEventListener('click', function () {
      if (isMobile()) {
        // Mobile: toggle off-canvas drawer
        if (sidebar && sidebar.classList.contains('mobile-open')) {
          closeMobileSidebar();
        } else {
          openMobileSidebar();
        }
      } else {
        // Desktop: toggle collapse
        setCollapsed(!document.body.classList.contains('sidebar-collapsed'));
      }
    });
  }

  if (overlay) {
    overlay.addEventListener('click', closeMobileSidebar);
  }

  // Close mobile sidebar when a nav link is clicked (for single-page-like UX)
  if (sidebar) {
    sidebar.querySelectorAll('.nav-link').forEach(function (link) {
      link.addEventListener('click', function () {
        if (isMobile()) closeMobileSidebar();
      });
    });
  }

  // Handle viewport resize: clean up mobile state when switching back to desktop
  window.addEventListener('resize', function () {
    if (!isMobile()) {
      closeMobileSidebar();
    }
  });

  // -----------------------------------------------------------------------
  // PROFILE DROPDOWN TOGGLE
  // -----------------------------------------------------------------------
  if (profileBtn && profileMenu) {
    profileBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      var open = profileMenu.classList.toggle('open');
      profileBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });

    // Close on outside click
    document.addEventListener('click', function (e) {
      if (!profileMenu.contains(e.target) && e.target !== profileBtn) {
        profileMenu.classList.remove('open');
        profileBtn.setAttribute('aria-expanded', 'false');
      }
    });

    // Close on Escape key
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && profileMenu.classList.contains('open')) {
        profileMenu.classList.remove('open');
        profileBtn.setAttribute('aria-expanded', 'false');
        profileBtn.focus();
      }
    });
  }

  // -----------------------------------------------------------------------
  // ACTIVE NAV ITEM DETECTION
  // Matches the current URL path to sidebar nav links and adds the active
  // class. The Django template already sets active_nav via context, but
  // this provides a client-side fallback for direct URL navigation.
  // -----------------------------------------------------------------------
  (function highlightActiveNav() {
    if (!sidebar) return;
    var currentPath = window.location.pathname;
    var links = sidebar.querySelectorAll('.nav-link');
    links.forEach(function (link) {
      var href = link.getAttribute('href');
      if (href && href !== '/' && currentPath.startsWith(href)) {
        var li = link.closest('.nav-item');
        if (li) li.classList.add('active');
      }
    });
  })();

  // -----------------------------------------------------------------------
  // INIT: Restore sidebar state after DOM is ready
  // -----------------------------------------------------------------------
  restoreCollapseState();

})();
