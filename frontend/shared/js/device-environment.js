/**
 * REPHONE AI — NEXUS LUXURY | Device Environment & Interactive Chart Tooltips
 * - Art-directed hover/focus tooltips for SVG chart data points ([data-nx-tip])
 * - IntersectionObserver pausing off-screen ambient liquid animations
 */
(function (global) {
  function initDeviceEnvironment() {
    // 1. Art-directed Chart Tooltip
    var tooltip = document.createElement('div');
    tooltip.className = 'nx-chart-tooltip';
    tooltip.setAttribute('role', 'tooltip');
    document.body.appendChild(tooltip);

    var activeTarget = null;

    function positionTooltip(clientX, clientY) {
      var pad = 14;
      var rect = tooltip.getBoundingClientRect();
      var left = Math.min(global.innerWidth - rect.width - pad, Math.max(pad, clientX + 14));
      var top = clientY - rect.height - 14;
      if (top < pad) top = clientY + 18;
      tooltip.style.left = left + 'px';
      tooltip.style.top = top + 'px';
    }

    function showTip(el, x, y) {
      var text = el.getAttribute('data-nx-tip');
      if (!text) return;
      activeTarget = el;
      tooltip.textContent = text;
      tooltip.classList.add('is-visible');
      positionTooltip(x, y);
    }

    function hideTip() {
      activeTarget = null;
      tooltip.classList.remove('is-visible');
    }

    document.querySelectorAll('[data-nx-tip]').forEach(function (el) {
      el.style.cursor = 'pointer';
      el.addEventListener('pointerenter', function (e) {
        showTip(el, e.clientX, e.clientY);
      });
      el.addEventListener('pointermove', function (e) {
        if (activeTarget === el) positionTooltip(e.clientX, e.clientY);
      });
      el.addEventListener('pointerleave', hideTip);
      el.addEventListener('focus', function () {
        var r = el.getBoundingClientRect();
        showTip(el, r.left + r.width / 2, r.top);
      });
      el.addEventListener('blur', hideTip);
    });

    // 2. Pause off-screen liquid CSS animations for smooth frame rates
    if (typeof IntersectionObserver !== 'undefined') {
      var liquidEls = document.querySelectorAll('.nx-liquid');
      if (liquidEls.length > 0) {
        var io = new IntersectionObserver(
          function (entries) {
            entries.forEach(function (entry) {
              entry.target.style.animationPlayState = entry.isIntersecting ? 'running' : 'paused';
            });
          },
          { rootMargin: '80px' }
        );
        liquidEls.forEach(function (el) { io.observe(el); });
      }
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initDeviceEnvironment);
  } else {
    initDeviceEnvironment();
  }
})(window);
