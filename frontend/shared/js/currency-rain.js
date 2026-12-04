/**
 * REPHONE AI — NEXUS LUXURY | Currency Rain
 * Continuous 3-layer drift of fictional, engraved, abstract financial paper.
 * No real currency artwork: serialled "NX" slips with guilloche engraving,
 * a geometric rosette and a foil seal. Sprites are pre-rendered once per slip
 * so the per-frame cost stays at one drawImage per object.
 */
(function (global) {
  'use strict';

  const THEMES = {
    overview: ['#A91F42', '#164F9B', '#25B8B0', '#C9A45A'],
    simulator: ['#F05D63', '#25B8B0', '#164F9B', '#EAD5A6'],
    advanced: ['#164F9B', '#25B8B0', '#DDE1E4', '#C9A45A'],
    fairdeal: ['#0D8563', '#C9A45A', '#A91F42', '#25B8B0'],
    depreciation: ['#F05D63', '#102F50', '#286CBB', '#C9A45A'],
    laboratory: ['#A91F42', '#25B8B0', '#80DDD0', '#EAD5A6'],
    explainable: ['#A91F42', '#25B8B0', '#EAD5A6', '#164F9B'],
    dataset: ['#25B8B0', '#C9A45A', '#164F9B', '#F05D63'],
    market: ['#F05D63', '#25B8B0', '#164F9B', '#C9A45A'],
    math: ['#A91F42', '#25B8B0', '#102F50', '#EAD5A6'],
    retraining: ['#126D68', '#164F9B', '#25B8B0', '#C9A45A'],
  };

  const reduceMotion =
    typeof global.matchMedia === 'function' &&
    global.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const coarse =
    typeof global.matchMedia === 'function' &&
    global.matchMedia('(pointer: coarse)').matches;

  function palette() {
    const key = (document.body && document.body.getAttribute('data-nx-theme')) || 'overview';
    return THEMES[key] || THEMES.overview;
  }

  const editorial =
    typeof document !== 'undefined' &&
    document.body &&
    document.body.getAttribute('data-nx-art') === 'editorial';

  function countFor(width) {
    if (editorial) {
      if (width < 640) return 0;
      if (width < 1100) return 8;
      if (width < 1500) return 13;
      return 16;
    }
    if (width < 640) return 8;
    if (width < 1100) return 18;
    if (width < 1500) return 30;
    return 38;
  }

  /**
   * Pre-render one slip into its own offscreen canvas (device-pixel aware).
   * Drawn in local space with the origin at the slip centre.
   */
  function buildSprite(slip, dark, dpr) {
    const pad = 4;
    const c = document.createElement('canvas');
    c.width = Math.ceil((slip.w + pad * 2) * dpr);
    c.height = Math.ceil((slip.h + pad * 2) * dpr);
    const g = c.getContext('2d');
    g.scale(dpr, dpr);
    g.translate(pad + slip.w / 2, pad + slip.h / 2);

    const hw = slip.w / 2;
    const hh = slip.h / 2;
    const ink = slip.color;
    const paper = dark ? 'rgba(255,247,233,0.16)' : 'rgba(255,253,248,0.9)';

    // Paper body with a warm edge gradient
    const paperGrad = g.createLinearGradient(-hw, -hh, hw, hh);
    paperGrad.addColorStop(0, dark ? 'rgba(255,247,233,0.22)' : '#FFFEFB');
    paperGrad.addColorStop(0.55, paper);
    paperGrad.addColorStop(1, dark ? 'rgba(242,217,167,0.12)' : 'rgba(242,217,167,0.26)');

    // Thin curved/bent paper silhouette so each note catches light realistically
    const arch = slip.curve || 1.6;
    g.beginPath();
    g.moveTo(-hw + 2.5, -hh);
    g.quadraticCurveTo(0, -hh + arch, hw - 2.5, -hh);
    g.quadraticCurveTo(hw, -hh, hw, -hh + 2.5);
    g.lineTo(hw, hh - 2.5);
    g.quadraticCurveTo(hw, hh, hw - 2.5, hh);
    g.quadraticCurveTo(0, hh - arch * 0.7, -hw + 2.5, hh);
    g.quadraticCurveTo(-hw, hh, -hw, hh - 2.5);
    g.lineTo(-hw, -hh + 2.5);
    g.quadraticCurveTo(-hw, -hh, -hw + 2.5, -hh);
    g.closePath();
    g.fillStyle = paperGrad;
    g.fill();
    g.strokeStyle = ink;
    g.globalAlpha = dark ? 0.68 : 0.60;
    g.lineWidth = 0.85;
    g.stroke();

    // Subtle specular lighting band across note face
    const sheen = g.createLinearGradient(-hw, -hh, hw * 0.4, hh);
    sheen.addColorStop(0, 'rgba(255,255,255,0)');
    sheen.addColorStop(0.45, dark ? 'rgba(234,213,166,0.12)' : 'rgba(255,255,255,0.45)');
    sheen.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = sheen;
    g.globalAlpha = 0.7;
    g.fill();

    // Double engraved frame
    g.globalAlpha = dark ? 0.38 : 0.34;
    g.lineWidth = 0.5;
    g.strokeRect(-hw + 2.6, -hh + 2.6, slip.w - 5.2, slip.h - 5.2);
    g.strokeRect(-hw + 4.2, -hh + 4.2, slip.w - 8.4, slip.h - 8.4);

    // Fine horizontal engraving hatching
    g.globalAlpha = dark ? 0.16 : 0.13;
    g.beginPath();
    for (let y = -hh + 6; y < hh - 5; y += 2.2) {
      g.moveTo(-hw + 6, y);
      g.lineTo(hw - 6, y);
    }
    g.stroke();

    // Guilloche wave band (parametric engraving, not currency artwork)
    g.globalAlpha = dark ? 0.5 : 0.46;
    g.lineWidth = 0.45;
    const bandH = Math.min(hh * 0.5, 9);
    for (let k = 0; k < 3; k++) {
      g.beginPath();
      for (let x = -hw + 7; x <= hw - 7; x += 1) {
        const y = -bandH + Math.sin((x / slip.w) * Math.PI * 5 + k * 0.9) * (bandH * 0.42) + k * 1.4;
        if (x === -hw + 7) g.moveTo(x, y);
        else g.lineTo(x, y);
      }
      g.stroke();
    }

    // Geometric rosette seal
    const r = Math.min(hw, hh) * 0.46;
    g.globalAlpha = dark ? 0.55 : 0.5;
    g.beginPath();
    g.arc(0, 0, r, 0, Math.PI * 2);
    g.stroke();
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2;
      g.beginPath();
      g.arc(Math.cos(a) * r * 0.5, Math.sin(a) * r * 0.5, r * 0.34, 0, Math.PI * 2);
      g.stroke();
    }
    g.beginPath();
    g.arc(0, 0, r * 0.24, 0, Math.PI * 2);
    g.fillStyle = ink;
    g.globalAlpha = dark ? 0.45 : 0.35;
    g.fill();

    // Foil seal (holographic chip)
    const foil = g.createLinearGradient(hw * 0.18, -hh * 0.7, hw * 0.7, -hh * 0.1);
    foil.addColorStop(0, '#EAD5A6');
    foil.addColorStop(0.5, '#80DDD0');
    foil.addColorStop(1, '#A91F42');
    g.globalAlpha = dark ? 0.6 : 0.55;
    g.fillStyle = foil;
    g.beginPath();
    g.arc(hw - 12, -hh + 8, 2.6, 0, Math.PI * 2);
    g.fill();

    // Serial
    g.globalAlpha = dark ? 0.9 : 0.72;
    g.fillStyle = ink;
    g.font = '600 ' + Math.max(5, Math.round(slip.h * 0.2)) + 'px "Source Code Pro", monospace';
    g.textAlign = 'left';
    g.textBaseline = 'top';
    g.fillText('NX' + slip.serial, -hw + 4.6, -hh + 3.6);

    // Micro denomination bars (abstract)
    g.globalAlpha = dark ? 0.5 : 0.4;
    g.fillRect(hw - 16, hh - 7, 11, 1.4);
    g.fillRect(hw - 13, hh - 4.2, 8, 1.1);

    return c;
  }

  function makeSlip(w, h, pal, seeded) {
    const roll = Math.random();
    const layer = roll < 0.54 ? 0 : roll < 0.88 ? 1 : 2;
    const scale =
      layer === 0 ? 0.50 + Math.random() * 0.22 :
      layer === 1 ? 0.80 + Math.random() * 0.28 :
      1.10 + Math.random() * 0.36;

    // On editorial screens, 92% of notes occupy strictly peripheral margins with calmer speed & opacity
    const sideBias = editorial
      ? Math.random() < 0.92
      : (w >= 1280 && (layer === 2 || Math.random() < 0.68));
    const marginFrac = editorial ? 0.17 : 0.25;
    const x = sideBias
      ? (Math.random() < 0.5 ? Math.random() * w * marginFrac : w - Math.random() * w * marginFrac)
      : Math.random() * w;
    const speedFactor = editorial ? 0.65 : 1.0;

    return {
      layer,
      x,
      y: seeded ? Math.random() * h : -70 - Math.random() * 180,
      w: (44 + Math.random() * 32) * scale,
      h: (19 + Math.random() * 14) * scale,
      curve: (Math.random() < 0.5 ? 1 : -1) * (1.1 + Math.random() * 1.4),
      vy: (layer === 0 ? 0.22 : layer === 1 ? 0.44 : 0.68) * (0.78 + Math.random() * 0.56) * speedFactor,
      vx: (Math.random() - 0.5) * 0.14,
      angle: (Math.random() - 0.5) * 0.72,
      va: (Math.random() - 0.5) * (editorial ? 0.0022 : 0.0036),
      swayPhase: Math.random() * Math.PI * 2,
      swaySpeed: 0.005 + Math.random() * 0.009,
      tumblePhase: Math.random() * Math.PI * 2,
      tumbleSpeed: (editorial ? 0.007 : 0.012) + Math.random() * 0.012,
      baseAlpha: editorial
        ? (layer === 0 ? 0.045 : layer === 1 ? 0.072 : 0.095)
        : (layer === 0 ? 0.09 : layer === 1 ? 0.135 : 0.175),
      color: pal[(Math.random() * pal.length) | 0],
      serial: String(100 + ((Math.random() * 899) | 0)),
      sprite: null,
    };
  }

  function init() {
    const canvas = document.getElementById('nx-currency-canvas');
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    const pal = palette();
    const dark = document.body.classList.contains('nx-universe-dark');
    let dpr = Math.min(global.devicePixelRatio || 1, 2);
    let width = global.innerWidth;
    let height = global.innerHeight;

    const pointer = { x: width * 0.5, y: height * 0.4, active: false };
    const slips = [];

    function resizeCanvas() {
      width = global.innerWidth;
      height = global.innerHeight;
      dpr = Math.min(global.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function addSlip(seeded) {
      const s = makeSlip(width, height, pal, seeded);
      s.sprite = buildSprite(s, dark, dpr);
      slips.push(s);
    }

    function rebuild(seeded) {
      slips.length = 0;
      const target = countFor(width);
      for (let i = 0; i < target; i++) addSlip(seeded);
    }

    function envelope(s) {
      const yn = Math.max(0, Math.min(1, s.y / height));
      let fade = 1;
      if (yn < 0.16) fade = yn / 0.16;
      else if (yn > 0.78) fade = Math.max(0, (1 - yn) / 0.22);
      // The centre stage stays readable; the outer bands carry more presence.
      const centre = Math.abs(s.x - width * 0.5) / (width * 0.5);
      const zone = width >= 1280 ? 0.34 + 0.78 * Math.min(1, centre) : 0.62;
      return s.baseAlpha * fade * zone * (dark ? 1.25 : 1);
    }

    function paint(alphaBoost) {
      ctx.clearRect(0, 0, width, height);
      // Far → near so larger slips sit on top with 3D tumble foreshortening
      for (let layer = 0; layer < 3; layer++) {
        for (let i = 0; i < slips.length; i++) {
          const s = slips[i];
          if (s.layer !== layer || !s.sprite) continue;
          const alpha = Math.min(0.36, envelope(s) * (alphaBoost || 1));
          if (alpha <= 0.004) continue;
          const flipY = 0.48 + 0.52 * Math.abs(Math.cos(s.tumblePhase || 0));
          const skewX = Math.sin(s.tumblePhase || 0) * 0.14;
          ctx.save();
          ctx.globalAlpha = alpha * (0.72 + 0.28 * flipY);
          ctx.translate(s.x, s.y);
          ctx.rotate(s.angle);
          ctx.transform(1, 0, skewX, flipY, 0, 0);
          ctx.drawImage(s.sprite, -(s.w / 2) - 4, -(s.h / 2) - 4, s.w + 8, s.h + 8);
          ctx.restore();
        }
      }
    }

    resizeCanvas();
    rebuild(true);

    if (reduceMotion) {
      paint();
      let rT;
      global.addEventListener('resize', () => {
        clearTimeout(rT);
        rT = setTimeout(() => { resizeCanvas(); rebuild(true); paint(); }, 180);
      });
      return;
    }

    if (!coarse) {
      document.addEventListener('pointermove', (e) => {
        pointer.x = e.clientX;
        pointer.y = e.clientY;
        pointer.active = true;
      }, { passive: true });
      document.addEventListener('pointerleave', () => { pointer.active = false; }, { passive: true });
    }

    let last = performance.now();
    let rafId = 0;
    function tick(now) {
      const dt = Math.min(2.4, (now - last) / 16.67) || 1;
      last = now;

      if (!document.hidden) {
        for (let i = 0; i < slips.length; i++) {
          const s = slips[i];
          s.swayPhase += s.swaySpeed * dt;
          s.tumblePhase += s.tumbleSpeed * dt;
          s.y += s.vy * dt;
          s.x += (s.vx + Math.sin(s.swayPhase) * 0.24) * dt;
          s.angle += s.va * dt;

          // Gentle mouse-reactive drift (repulsion, not attraction)
          if (pointer.active && !coarse) {
            const dx = s.x - pointer.x;
            const dy = s.y - pointer.y;
            const d2 = dx * dx + dy * dy;
            if (d2 < 30000 && d2 > 16) {
              const d = Math.sqrt(d2);
              const force = (1 - d / 173) * 0.48;
              s.x += (dx / d) * force;
              s.y += (dy / d) * force * 0.58;
            }
          }

          if (s.y > height + 80) {
            slips[i] = makeSlip(width, height, pal, false);
            slips[i].sprite = buildSprite(slips[i], dark, dpr);
          } else if (s.x < -120) s.x = width + 80;
          else if (s.x > width + 120) s.x = -80;
        }
        paint();
      }
      rafId = global.requestAnimationFrame(tick);
    }
    rafId = global.requestAnimationFrame(tick);

    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) last = performance.now();
    });
    global.addEventListener('pagehide', () => {
      if (rafId) global.cancelAnimationFrame(rafId);
    });

    let rT;
    global.addEventListener('resize', () => {
      clearTimeout(rT);
      rT = setTimeout(() => {
        resizeCanvas();
        rebuild(true);
      }, 200);
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})(window);
