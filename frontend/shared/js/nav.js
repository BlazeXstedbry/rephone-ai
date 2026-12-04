/**
 * Shared navigation helpers for RePhone AI — Multiverse static pages.
 * Enhances the existing floating capsule nav, More Tools menu, and mobile drawer
 * without altering the exported layout or visual styling.
 */
(function () {
  function syncAria() {
    var path = window.location.pathname;
    var links = document.querySelectorAll('header nav a[href], #mobileDrawer a[href], #moreToolsMenu a[href]');
    links.forEach(function (link) {
      var href = link.getAttribute('href') || '';
      var folder = href.replace(/^(\.\.\/|\/)/, '').replace(/\/code\.html$/, '');
      if (folder && path.indexOf('/' + folder + '/') !== -1) {
        link.setAttribute('aria-current', 'page');
      }
    });
  }

  document.addEventListener('click', function (e) {
    var menu = document.getElementById('moreToolsMenu');
    var btn = document.getElementById('moreToolsBtn');
    if (menu && btn && !menu.contains(e.target) && !btn.contains(e.target)) {
      menu.classList.add('hidden');
      btn.setAttribute('aria-expanded', 'false');
    }
  });

  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    var menu = document.getElementById('moreToolsMenu');
    var btn = document.getElementById('moreToolsBtn');
    var drawer = document.getElementById('mobileDrawer');
    var mobBtn = document.getElementById('mobileMenuBtn');
    if (menu && !menu.classList.contains('hidden')) {
      menu.classList.add('hidden');
      if (btn) btn.setAttribute('aria-expanded', 'false');
    }
    if (drawer && !drawer.classList.contains('hidden')) {
      drawer.classList.add('hidden');
      if (mobBtn) mobBtn.setAttribute('aria-expanded', 'false');
    }
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', syncAria);
  } else {
    syncAria();
  }
})();
