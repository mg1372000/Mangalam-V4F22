/* SECTION: Browser route navigation  VERSION: 1.1 */
/* Maps clean browser paths to the existing single-page sections. API routes and auth/session handling are untouched. */
(function () {
  'use strict';
  const pathToPage = {
    '/dashboard': 'dashboard', '/bmr': 'batch', '/batch': 'batch',
    '/samples': 'samples', '/qc': 'qc', '/reports': 'reports',
    '/archive': 'archive', '/audit': 'audit', '/admin': 'settings',
    '/handover': 'handover', '/logsheet': 'clog', '/materials': 'materials',
    '/suggestions': 'suggestions', '/overtime': 'overtime', '/users': 'users'
  };
  const pageToPath = {
    dashboard: '/dashboard', batch: '/bmr', samples: '/samples', qc: '/qc',
    reports: '/reports', archive: '/archive', audit: '/audit', settings: '/admin',
    handover: '/handover', clog: '/logsheet', materials: '/materials',
    suggestions: '/suggestions', overtime: '/overtime', users: '/users'
  };
  const normalizedPath = function () {
    const path = window.location.pathname;
    return (path.length > 1 && path.endsWith('/') ? path.slice(0, -1) : path) || '/';
  };
  const originalShowPage = window.showPage;
  if (typeof originalShowPage !== 'function') return;

  let initialNavigation = true;
  let handlingPopState = false;
  window.showPage = function (page) {
    let target = page;
    if (initialNavigation) {
      initialNavigation = false;
      target = pathToPage[normalizedPath()] || page;
    }
    const result = originalShowPage.apply(this, [target]);
    if (typeof currentPage !== 'undefined' && currentPage === target) {
      const path = pageToPath[target];
      if (path && window.location.pathname !== path) {
        if (handlingPopState) window.history.replaceState({ page: target }, '', path);
        else window.history.pushState({ page: target }, '', path);
      }
    }
    return result;
  };

  window.addEventListener('popstate', function () {
    const page = pathToPage[normalizedPath()];
    if (!page) return;
    handlingPopState = true;
    try { window.showPage(page); }
    finally { handlingPopState = false; }
  });
})();
