/**
 * REPHONE AI — NEXUS Spatial Universe Engine
 * - 3-Layer Canvas Currency Rain (fictional engraved financial slips, 3-stage alpha fade)
 * - Interactive ParticleMorph Canvas (constellation & cursor-responsive particles)
 * - Pointer Parallax, Chrome Highlight Tracking, Magnetic CTAs, 3D Card Tilt
 * - Respects touch devices, document.hidden, and prefers-reduced-motion
 */
(function (global) {
  var reducedMotion =
    typeof global.matchMedia === 'function' &&
    global.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var isCoarsePointer =
    typeof global.matchMedia === 'function' &&
    global.matchMedia('(pointer: coarse)').matches;

  var THEMES = {
    overview: ['#D5A648', '#087D5A', '#FF655B', '#F2D9A7'],
    simulator: ['#F2D9A7', '#FF655B', '#087D5A', '#D5A648'],
    advanced: ['#29AC83', '#D5A648', '#F09AB4', '#F2D9A7'],
    fairdeal: ['#087D5A', '#F0BB42', '#BD244C', '#27B8AC'],
    depreciation: ['#FF873B', '#FF655B', '#087D5A', '#D5A648'],
    laboratory: ['#29AC83', '#A0E5C6', '#27B8AC', '#D5A648'],
    explainable: ['#087D5A', '#FF655B', '#F2D9A7', '#D5A648'],
    dataset: ['#27B8AC', '#D5A648', '#087D5A', '#F09AB4'],
    market: ['#FF655B', '#27B8AC', '#D5A648', '#CE469A'],
    math: ['#FF873B', '#087D5A', '#BD244C', '#27B8AC'],
    retraining: ['#29AC83', '#FF873B', '#A0E5C6', '#D5A648'],
  };

  function getPalette() {
    var key = (document.body && document.body.getAttribute('data-nx-theme')) || 'overview';
    return THEMES[key] || THEMES.overview;
  }

  function getSlipCount(width) {
    if (width < 640) return 14;
    if (width < 1100) return 24;
    return 44;
  }

  function createSlip(w, h, palette, randomY) {
    var layerRoll = Math.random();
    // 0 = background (small, faint), 1 = middle, 2 = foreground (edge-biased, slightly larger)
    var layer = layerRoll < 0.52 ? 0 : layerRoll < 0.88 ? 1 : 2;
    var scale = layer === 0 ? 0.55 + Math.random() * 0.25 : layer === 1 ? 0.85 + Math.random() * 0.3 : 1.15 + Math.random() * 0.35;
    var x =
      layer === 2
        ? Math.random() < 0.5
          ? Math.random() * w * 0.22
          : w - Math.random() * w * 0.22
        : Math.random() * w;

    return {
      layer: layer,
      x: x,
      y: randomY ? Math.random() * h : -80 - Math.random() * 140,
      w: (52 + Math.random() * 24) * scale,
      h: (24 + Math.random() * 10) * scale,
      vy: (layer === 0 ? 0.28 : layer === 1 ? 0.52 : 0.78) * (0.8 + Math.random() * 0.55),
      vx: (Math.random() - 0.5) * 0.22,
      angle: (Math.random() - 0.5) * 0.6,
      va: (Math.random() - 0.5) * 0.0045,
      swayPhase: Math.random() * Math.PI * 2,
      swaySpeed: 0.008 + Math.random() * 0.012,
      baseAlpha: layer === 0 ? 0.075 : layer === 1 ? 0.115 : 0.145,
      color: palette[Math.floor(Math.random() * palette.length)],
      serial: String(100 + Math.floor(Math.random() * 899)),
    };
  }

  function drawEngravedSlip(ctx, slip, alpha, isDark) {
    if (alpha <= 0.005) return;
    ctx.save();
    ctx.translate(slip.x, slip.y);
    ctx.rotate(slip.angle);
    ctx.globalAlpha = alpha;

    var hw = slip.w / 2;
    var hh = slip.h / 2;

    // Paper base
    ctx.fillStyle = isDark ? 'rgba(255, 247, 233, 0.18)' : 'rgba(255, 253, 248, 0.85)';
    ctx.strokeStyle = slip.color;
    ctx.lineWidth = 1.05;
    ctx.beginPath();
    ctx.roundRect(-hw, -hh, slip.w, slip.h, 3);
    ctx.fill();
    ctx.stroke();

    // Inner guilloche frame
    ctx.lineWidth = 0.6;
    ctx.strokeStyle = slip.color;
    ctx.strokeRect(-hw + 3.5, -hh + 3.5, slip.w - 7, slip.h - 7);

    // Center geometric seal (non-currency abstract medallion)
    ctx.beginPath();
    ctx.arc(0, 0, Math.min(hw, hh) * 0.42, 0, Math.PI * 2);
    ctx.stroke();

    // Fine horizontal engraving lines
    ctx.beginPath();
    ctx.moveTo(-hw + 7, -2);
    ctx.lineTo(-hw * 0.35, -2);
    ctx.moveTo(hw * 0.35, 2);
    ctx.lineTo(hw - 7, 2);
    ctx.stroke();

    // Abstract serial numeral
    ctx.fillStyle = slip.color;
    ctx.font = '600 ' + Math.max(6, Math.round(slip.h * 0.24)) + 'px "Source Code Pro", monospace';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.fillText('NX' + slip.serial, -hw + 5, -hh + 4.5);

    ctx.restore();
  }

  function initUniverse() {
    var currencyCanvas = document.getElementById('nx-currency-canvas');
    var particleCanvas = document.getElementById('nx-particle-canvas');
    if (!currencyCanvas) return;

    var ctx = currencyCanvas.getContext('2d');
    var pCtx = particleCanvas ? particleCanvas.getContext('2d') : null;
    var palette = getPalette();
    var isDark = document.body.classList.contains('nx-universe-dark');

    var dpr = Math.min(global.devicePixelRatio || 1, 2);
    var width = global.innerWidth;
    var height = global.innerHeight;
    var pointer = { x: width * 0.5, y: height * 0.35, active: false };

    function resize() {
      width = global.innerWidth;
      height = global.innerHeight;
      dpr = Math.min(global.devicePixelRatio || 1, 2);
      currencyCanvas.width = Math.floor(width * dpr);
      currencyCanvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      if (particleCanvas && pCtx) {
        particleCanvas.width = Math.floor(width * dpr);
        particleCanvas.height = Math.floor(height * dpr);
        pCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
      }
    }
    resize();

    var slips = [];
    var targetCount = getSlipCount(width);
    for (var i = 0; i < targetCount; i++) {
      slips.push(createSlip(width, height, palette, true));
    }

    var particles = [];
    var pCount = width < 640 ? 16 : width < 1100 ? 28 : 42;
    for (var j = 0; j < pCount; j++) {
      particles.push({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * 0.28,
        vy: (Math.random() - 0.5) * 0.28,
        r: 1.1 + Math.random() * 1.9,
        color: palette[j % palette.length],
        alpha: 0.22 + Math.random() * 0.35,
      });
    }

    function renderStatic() {
      ctx.clearRect(0, 0, width, height);
      slips.slice(0, 18).forEach(function (s) {
        var edgeDist = Math.min(s.x, width - s.x) / (width * 0.5);
        var alpha = s.baseAlpha * (0.45 + 0.55 * (1 - edgeDist));
        drawEngravedSlip(ctx, s, alpha, isDark);
      });
    }

    if (reducedMotion) {
      renderStatic();
      global.addEventListener('resize', function () {
        resize();
        renderStatic();
      });
      return;
    }

    var rafId = null;
    function tick() {
      if (document.hidden) {
        rafId = global.requestAnimationFrame(tick);
        return;
      }

      ctx.clearRect(0, 0, width, height);
      for (var i = 0; i < slips.length; i++) {
        var s = slips[i];
        s.swayPhase += s.swaySpeed;
        s.y += s.vy;
        s.x += s.vx + Math.sin(s.swayPhase) * 0.24;
        s.angle += s.va;

        // Subtle pointer repulsion
        if (pointer.active && !isCoarsePointer) {
          var dx = s.x - pointer.x;
          var dy = s.y - pointer.y;
          var distSq = dx * dx + dy * dy;
          if (distSq < 26000 && distSq > 4) {
            var force = (1 - Math.sqrt(distSq) / 161) * 0.45;
            s.x += (dx / Math.sqrt(distSq)) * force;
          }
        }

        if (s.y > height + 90) {
          slips[i] = createSlip(width, height, palette, false);
          continue;
        }

        // Multi-stage vertical + center-readability alpha envelope
        var yNorm = Math.max(0, Math.min(1, s.y / height));
        var vFade = 1;
        if (yNorm < 0.14) vFade = yNorm / 0.14;
        else if (yNorm > 0.80) vFade = Math.max(0, (1 - yNorm) / 0.20);

        // Keep center slightly calmer (4-14%) and sides richer
        var centerDist = Math.abs(s.x - width * 0.5) / (width * 0.5);
        var zoneFactor = width >= 1280 ? 0.42 + 0.68 * Math.min(1, centerDist) : 0.65;
        var alpha = s.baseAlpha * vFade * zoneFactor * (isDark ? 1.35 : 1);

        drawEngravedSlip(ctx, s, alpha, isDark);
      }

      // ParticleMorph layer
      if (pCtx) {
        pCtx.clearRect(0, 0, width, height);
        for (var k = 0; k < particles.length; k++) {
          var p = particles[k];
          p.x += p.vx;
          p.y += p.vy;
          if (p.x < 0) p.x = width;
          if (p.x > width) p.x = 0;
          if (p.y < 0) p.y = height;
          if (p.y > height) p.y = 0;

          if (pointer.active && !isCoarsePointer) {
            var pdx = pointer.x - p.x;
            var pdy = pointer.y - p.y;
            var pDist = Math.sqrt(pdx * pdx + pdy * pdy);
            if (pDist < 190 && pDist > 12) {
              p.x += (pdx / pDist) * 0.25;
              p.y += (pdy / pDist) * 0.25;
            }
          }

          pCtx.beginPath();
          pCtx.globalAlpha = p.alpha;
          pCtx.fillStyle = p.color;
          pCtx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
          pCtx.fill();
        }
      }

      rafId = global.requestAnimationFrame(tick);
    }

    rafId = global.requestAnimationFrame(tick);

    global.addEventListener('resize', function () {
      resize();
      var desired = getSlipCount(width);
      while (slips.length < desired) slips.push(createSlip(width, height, palette, true));
      if (slips.length > desired) slips.length = desired;
    });

    if (!isCoarsePointer) {
      var parallaxEls = document.querySelectorAll('[data-nx-parallax]');
      var chromeEls = document.querySelectorAll('[data-nx-chrome]');

      document.addEventListener('pointermove', function (e) {
        pointer.x = e.clientX;
        pointer.y = e.clientY;
        pointer.active = true;

        document.documentElement.style.setProperty('--nx-mx', e.clientX + 'px');
        document.documentElement.style.setProperty('--nx-my', e.clientY + 'px');

        var nx = (e.clientX / width - 0.5) * 2;
        var ny = (e.clientY / height - 0.5) * 2;

        parallaxEls.forEach(function (el) {
          var depth = parseFloat(el.getAttribute('data-nx-parallax')) || 12;
          el.style.transform =
            'translate3d(' + (nx * depth).toFixed(1) + 'px, ' + (ny * depth * 0.7).toFixed(1) + 'px, 0)';
        });

        chromeEls.forEach(function (el) {
          var rect = el.getBoundingClientRect();
          if (rect.width > 0 && rect.height > 0) {
            var lx = (((e.clientX - rect.left) / rect.width) * 100).toFixed(1) + '%';
            var ly = (((e.clientY - rect.top) / rect.height) * 100).toFixed(1) + '%';
            el.style.setProperty('--nx-lx', lx);
            el.style.setProperty('--nx-ly', ly);
          }
        });
      });

      document.querySelectorAll('[data-nx-magnetic]').forEach(function (btn) {
        btn.addEventListener('pointermove', function (e) {
          var rect = btn.getBoundingClientRect();
          var dx = (e.clientX - (rect.left + rect.width / 2)) * 0.14;
          var dy = (e.clientY - (rect.top + rect.height / 2)) * 0.14;
          btn.style.transform = 'translate3d(' + dx.toFixed(1) + 'px, ' + dy.toFixed(1) + 'px, 0)';
        });
        btn.addEventListener('pointerleave', function () {
          btn.style.transform = '';
        });
      });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initUniverse);
  } else {
    initUniverse();
  }
})(window);
