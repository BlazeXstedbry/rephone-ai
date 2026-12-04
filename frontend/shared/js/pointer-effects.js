/**
 * REPHONE AI — NEXUS LUXURY | Cursor-Responsive Interaction Engine
 * - Subtle pointer parallax ([data-nx-parallax])
 * - Magnetic button hover ([data-nx-magnetic])
 * - Liquid pointer ripples (.nx-liquid-ripple)
 * - Dynamic ChromeMorph reflections ([data-nx-chrome])
 * - Subtle 3D tilt & elevation ([data-nx-tilt])
 * - Ambient cursor light (--nx-mx, --nx-my)
 * Disabled cleanly on touch devices and prefers-reduced-motion.
 */
(function (global) {
  var reducedMotion =
    typeof global.matchMedia === 'function' &&
    global.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var isCoarse =
    typeof global.matchMedia === 'function' &&
    global.matchMedia('(pointer: coarse)').matches;

  if (reducedMotion || isCoarse) return;

  function initPointerEffects() {
    var editorial = document.body && document.body.getAttribute('data-nx-art') === 'editorial';
    var maxParallax = editorial ? 6 : 16;
    var maxTilt = editorial ? 3.0 : 4.5;
    var maxMagnet = editorial ? 3.5 : 7;
    var parallaxEls = document.querySelectorAll('[data-nx-parallax]');
    var chromeEls = document.querySelectorAll('[data-nx-chrome]');
    var width = global.innerWidth;
    var height = global.innerHeight;

    var pendingRaf = 0;
    var lastMove = null;

    global.addEventListener('resize', function () {
      width = global.innerWidth || 1280;
      height = global.innerHeight || 720;
    });

    function flushPointer() {
      pendingRaf = 0;
      if (!lastMove) return;
      var cx = lastMove.clientX;
      var cy = lastMove.clientY;
      document.documentElement.style.setProperty('--nx-mx', cx + 'px');
      document.documentElement.style.setProperty('--nx-my', cy + 'px');

      var nx = (cx / (width || 1) - 0.5) * 2;
      var ny = (cy / (height || 1) - 0.5) * 2;

      parallaxEls.forEach(function (el) {
        var rawDepth = parseFloat(el.getAttribute('data-nx-parallax')) || 8;
        var scaledDepth = editorial ? rawDepth * 0.45 : rawDepth;
        var depth = Math.max(-maxParallax, Math.min(maxParallax, scaledDepth));
        el.style.transform =
          'translate3d(' + (nx * depth).toFixed(1) + 'px, ' + (ny * depth * 0.55).toFixed(1) + 'px, 0)';
      });

      chromeEls.forEach(function (el) {
        var rect = el.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0) {
          var lx = (((cx - rect.left) / rect.width) * 100).toFixed(1) + '%';
          var ly = (((cy - rect.top) / rect.height) * 100).toFixed(1) + '%';
          el.style.setProperty('--nx-lx', lx);
          el.style.setProperty('--nx-ly', ly);
        }
      });
    }

    document.addEventListener('pointermove', function (e) {
      lastMove = { clientX: e.clientX, clientY: e.clientY };
      if (!pendingRaf) {
        pendingRaf = global.requestAnimationFrame(flushPointer);
      }
    }, { passive: true });

    global.addEventListener('pagehide', function () {
      if (pendingRaf) {
        global.cancelAnimationFrame(pendingRaf);
        pendingRaf = 0;
      }
    });

    // Magnetic hover on primary CTAs
    document.querySelectorAll('[data-nx-magnetic]').forEach(function (btn) {
      btn.addEventListener('pointermove', function (e) {
        var rect = btn.getBoundingClientRect();
        var dx = Math.max(-maxMagnet, Math.min(maxMagnet, (e.clientX - (rect.left + rect.width / 2)) * 0.12));
        var dy = Math.max(-maxMagnet * 0.7, Math.min(maxMagnet * 0.7, (e.clientY - (rect.top + rect.height / 2)) * 0.12));
        btn.style.transform = 'translate3d(' + dx.toFixed(1) + 'px, ' + dy.toFixed(1) + 'px, 0)';
      });
      btn.addEventListener('pointerleave', function () {
        btn.style.transform = '';
      });
    });

    // Subtle 3D tilt & elevation on selected sculptural surfaces
    document.querySelectorAll('[data-nx-tilt]').forEach(function (card) {
      card.addEventListener('pointermove', function (e) {
        var rect = card.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        var px = (e.clientX - rect.left) / rect.width - 0.5;
        var py = (e.clientY - rect.top) / rect.height - 0.5;
        var rx = Math.max(-maxTilt, Math.min(maxTilt, -py * maxTilt)).toFixed(2);
        var ry = Math.max(-maxTilt, Math.min(maxTilt, px * maxTilt)).toFixed(2);
        card.style.transform = 'perspective(1100px) rotateX(' + rx + 'deg) rotateY(' + ry + 'deg) translateY(-2px)';
      }, { passive: true });
      card.addEventListener('pointerleave', function () {
        card.style.transform = '';
      });
    });

    // Liquid pointer ripple wave on click inside .nx-liquid-ripple panels
    document.querySelectorAll('.nx-liquid-ripple').forEach(function (panel) {
      panel.addEventListener('pointerdown', function (e) {
        if (e.target && e.target.closest && e.target.closest('input, select, button, a')) return;
        var rect = panel.getBoundingClientRect();
        var wave = document.createElement('span');
        wave.className = 'nx-ripple-wave';
        wave.style.left = (e.clientX - rect.left) + 'px';
        wave.style.top = (e.clientY - rect.top) + 'px';
        panel.appendChild(wave);
        setTimeout(function () {
          if (wave.parentNode) wave.parentNode.removeChild(wave);
        }, 720);
      });
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initPointerEffects);
  } else {
    initPointerEffects();
  }
})(window);
