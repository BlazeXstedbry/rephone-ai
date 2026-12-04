/**
 * REPHONE AI — NEXUS LUXURY | ParticleMorph Engine
 * One canvas, low count, high intent:
 *  - ambient constellation that drifts with the page
 *  - morphs into a smartphone silhouette and a technical lattice
 *  - follows chart trajectories on demand (NexusParticles.followPath)
 *  - gathers around important values (NexusParticles.gather)
 * Public API: window.NexusParticles
 */
(function (global) {
  'use strict';

  const THEMES = {
    overview: ['#25B8B0', '#EAD5A6', '#A91F42', '#164F9B'],
    simulator: ['#EAD5A6', '#F05D63', '#25B8B0', '#164F9B'],
    advanced: ['#164F9B', '#DDE1E4', '#25B8B0', '#C9A45A'],
    fairdeal: ['#0D8563', '#C9A45A', '#A91F42', '#25B8B0'],
    depreciation: ['#F05D63', '#102F50', '#286CBB', '#80DDD0'],
    laboratory: ['#25B8B0', '#80DDD0', '#A91F42', '#EAD5A6'],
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

  let api = null;

  // ---------------------------------------------------------------------------
  // Shape generators (screen-space target points)
  // ---------------------------------------------------------------------------

  function phoneTargets(w, h, n) {
    const cw = Math.min(250, w * 0.26);
    const ch = cw * 2.02;
    const cx = w * 0.5;
    const cy = h * 0.5;
    const left = cx - cw / 2;
    const top = cy - ch / 2;
    const r = cw * 0.16;
    const pts = [];

    // Rounded-rectangle perimeter
    const perimeter = 2 * (cw + ch) - (8 - 2 * Math.PI) * r;
    for (let i = 0; i < n * 0.62; i++) {
      let d = (i / (n * 0.62)) * perimeter;
      let x, y;
      if (d < cw - 2 * r) { x = left + r + d; y = top; }
      else if ((d -= cw - 2 * r) < Math.PI * r / 2) {
        const a = -Math.PI / 2 + d / r; x = left + cw - r + Math.cos(a) * r; y = top + r + Math.sin(a) * r;
      } else if ((d -= Math.PI * r / 2) < ch - 2 * r) {
        x = left + cw; y = top + r + d;
      } else if ((d -= ch - 2 * r) < Math.PI * r / 2) {
        const a = d / r; x = left + cw - r + Math.cos(a) * r; y = top + ch - r + Math.sin(a) * r;
      } else if ((d -= Math.PI * r / 2) < cw - 2 * r) {
        x = left + cw - r - d; y = top + ch;
      } else if ((d -= cw - 2 * r) < Math.PI * r / 2) {
        const a = Math.PI / 2 + d / r; x = left + r + Math.cos(a) * r; y = top + ch - r + Math.sin(a) * r;
      } else if ((d -= Math.PI * r / 2) < ch - 2 * r) {
        x = left; y = top + ch - r - d;
      } else {
        d -= ch - 2 * r;
        const a = Math.PI + d / r; x = left + r + Math.cos(a) * r; y = top + r + Math.sin(a) * r;
      }
      pts.push({ x, y });
    }

    // Camera island: concentric rings
    const camX = left + cw * 0.7;
    const camY = top + cw * 0.28;
    for (let i = 0; i < n * 0.14; i++) {
      const a = (i / (n * 0.14)) * Math.PI * 2;
      pts.push({ x: camX + Math.cos(a) * cw * 0.13, y: camY + Math.sin(a) * cw * 0.13 });
    }

    // Screen scan lines
    for (let i = 0; i < n * 0.24; i++) {
      const t = i / (n * 0.24);
      pts.push({
        x: left + cw * (0.2 + (i % 3) * 0.2),
        y: top + ch * (0.4 + t * 0.42),
      });
    }

    return pts.slice(0, n);
  }

  function latticeTargets(w, h, n) {
    const pts = [];
    for (let i = 0; i < n; i++) {
      const edge = i % 2 === 0;
      const t = i / n;
      if (edge) {
        const y = 90 + t * (h - 180);
        pts.push({ x: i % 4 === 0 ? w * 0.045 : w * 0.955, y });
      } else {
        const x = 60 + t * (w - 120);
        pts.push({ x, y: i % 5 === 0 ? h * 0.16 : h * 0.88 });
      }
    }
    return pts;
  }

  function circuitTargets(w, h, n) {
    const pts = [];
    for (let i = 0; i < n; i++) {
      const side = i % 2 === 0 ? 0.06 : 0.94;
      const band = ((i >> 1) % 6) / 6;
      const y = 110 + band * (h - 220);
      const step = (i % 4) * 14;
      pts.push({ x: w * side + (side < 0.5 ? step : -step), y });
    }
    return pts;
  }

  function resamplePath(points, n) {
    if (!points || points.length < 2) return [];
    const out = [];
    const segs = [];
    let total = 0;
    for (let i = 1; i < points.length; i++) {
      const a = points[i - 1];
      const b = points[i];
      const len = Math.hypot(b.x - a.x, b.y - a.y);
      segs.push({ a, b, len });
      total += len;
    }
    for (let i = 0; i < n; i++) {
      let d = (i / (n - 1)) * total;
      let seg = segs[0];
      for (let s = 0; s < segs.length; s++) {
        if (d <= segs[s].len) { seg = segs[s]; break; }
        d -= segs[s].len;
        seg = segs[s];
      }
      const t = seg.len ? Math.min(1, d / seg.len) : 0;
      out.push({
        x: seg.a.x + (seg.b.x - seg.a.x) * t + (Math.random() - 0.5) * 9,
        y: seg.a.y + (seg.b.y - seg.a.y) * t + (Math.random() - 0.5) * 9,
      });
    }
    return out;
  }

  // ---------------------------------------------------------------------------
  // Engine
  // ---------------------------------------------------------------------------

  function create() {
    const canvas = document.getElementById('nx-particle-canvas');
    if (!canvas) return null;

    const ctx = canvas.getContext('2d');
    const key = (document.body && document.body.getAttribute('data-nx-theme')) || 'overview';
    const pal = THEMES[key] || THEMES.overview;
    const dark = document.body.classList.contains('nx-universe-dark');

    const editorial = document.body.getAttribute('data-nx-art') === 'editorial';
    let dpr = Math.min(global.devicePixelRatio || 1, 2);
    let width = global.innerWidth;
    let height = global.innerHeight;
    const pointer = { x: width / 2, y: height / 2, active: false };

    const count = editorial
      ? (reduceMotion || coarse || width < 900 ? 0 : 24)
      : (reduceMotion ? 18 : coarse ? 26 : width < 900 ? 38 : 64);
    const nodes = [];
    let mode = 'ambient';
    let targets = null;
    let modeUntil = 0;
    let autoCycle = !editorial && document.body.getAttribute('data-nx-particles') === 'morph';

    function resize() {
      width = global.innerWidth;
      height = global.innerHeight;
      dpr = Math.min(global.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    resize();

    for (let i = 0; i < count; i++) {
      const z = 0.6 + Math.random() * 0.8;
      const inLeft = i % 2 === 0;
      const startX = editorial
        ? (inLeft ? Math.random() * width * 0.18 : width - Math.random() * width * 0.18)
        : Math.random() * width;
      nodes.push({
        x: startX,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * (editorial ? 0.18 : 0.28) * z,
        vy: (Math.random() - 0.5) * (editorial ? 0.18 : 0.28) * z,
        r: (0.95 + Math.random() * 1.45) * (0.75 + 0.35 * z),
        z,
        color: pal[i % pal.length],
        alpha: ((editorial ? (dark ? 0.26 : 0.18) : (dark ? 0.44 : 0.30)) + Math.random() * (editorial ? 0.16 : 0.30)) * (0.65 + 0.35 * z),
        phase: Math.random() * Math.PI * 2,
      });
    }

    function setTargets(kind) {
      mode = kind;
      if (kind === 'phone') targets = phoneTargets(width, height, nodes.length);
      else if (kind === 'lattice') targets = latticeTargets(width, height, nodes.length);
      else if (kind === 'circuit') targets = circuitTargets(width, height, nodes.length);
      else targets = null;
      modeUntil = performance.now() + 9000;
    }

    function draw() {
      ctx.clearRect(0, 0, width, height);

      // Constellation lines first (subtle, only for close nodes)
      ctx.lineWidth = 0.7;
      for (let i = 0; i < nodes.length; i++) {
        for (let j = i + 1; j < nodes.length; j++) {
          const dx = nodes[i].x - nodes[j].x;
          const dy = nodes[i].y - nodes[j].y;
          const d2 = dx * dx + dy * dy;
          if (d2 < 8100) {
            ctx.globalAlpha = (1 - d2 / 8100) * 0.12;
            ctx.strokeStyle = nodes[i].color;
            ctx.beginPath();
            ctx.moveTo(nodes[i].x, nodes[i].y);
            ctx.lineTo(nodes[j].x, nodes[j].y);
            ctx.stroke();
          }
        }
      }

      for (let i = 0; i < nodes.length; i++) {
        const p = nodes[i];
        ctx.beginPath();
        ctx.globalAlpha = p.alpha;
        ctx.fillStyle = p.color;
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fill();

        // A small halo on the brightest nodes
        if (p.r > 2.5) {
          ctx.globalAlpha = p.alpha * 0.18;
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.r * 3.2, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      ctx.globalAlpha = 1;
    }

    let rafId = 0;
    function step(now) {
      if (!document.hidden) {
        if (autoCycle && mode === 'ambient' && targets === null && now > modeUntil) {
          const order = ['phone', 'lattice', 'circuit'];
          const next = order[Math.floor(Math.random() * order.length)];
          setTargets(next);
          modeUntil = now + 8000;
        } else if (autoCycle && targets !== null && now > modeUntil) {
          setTargets('ambient');
          modeUntil = now + 7000;
        }

        for (let i = 0; i < nodes.length; i++) {
          const p = nodes[i];
          if (targets && targets[i]) {
            const t = targets[i];
            p.x += (t.x - p.x) * 0.045;
            p.y += (t.y - p.y) * 0.045;
            p.x += Math.sin(now * 0.0007 + p.phase) * 0.16;
            p.y += Math.cos(now * 0.0006 + p.phase) * 0.16;
          } else {
            p.x += p.vx;
            p.y += p.vy;
            if (p.x < -20) p.x = width + 20;
            if (p.x > width + 20) p.x = -20;
            if (p.y < -20) p.y = height + 20;
            if (p.y > height + 20) p.y = -20;
          }

          if (pointer.active && !coarse) {
            const dx = pointer.x - p.x;
            const dy = pointer.y - p.y;
            const d = Math.hypot(dx, dy);
            if (d < 170 && d > 16) {
              const push = (1 - d / 170);
              p.x -= (dx / d) * push * (targets ? 1.5 : 0.5);
              p.y -= (dy / d) * push * (targets ? 1.5 : 0.5);
            }
          }
        }
        draw();
      }
      rafId = global.requestAnimationFrame(step);
    }

    if (!coarse) {
      document.addEventListener('pointermove', (e) => {
        pointer.x = e.clientX;
        pointer.y = e.clientY;
        pointer.active = true;
      }, { passive: true });
      document.addEventListener('pointerleave', () => { pointer.active = false; }, { passive: true });
    }

    global.addEventListener('resize', () => {
      resize();
      if (mode === 'phone') targets = phoneTargets(width, height, nodes.length);
      if (mode === 'lattice') targets = latticeTargets(width, height, nodes.length);
      if (mode === 'circuit') targets = circuitTargets(width, height, nodes.length);
    });
    global.addEventListener('pagehide', () => {
      if (rafId) global.cancelAnimationFrame(rafId);
    });

    if (reduceMotion) {
      draw();
      return {
        morphTo() {},
        release() {},
        gather() {},
        followPath() {},
      };
    }

    rafId = global.requestAnimationFrame(step);

    return {
      morphTo(kind) {
        autoCycle = false;
        setTargets(kind);
        modeUntil = performance.now() + 12000;
      },
      release() {
        targets = null;
        mode = 'ambient';
        modeUntil = performance.now() + 7000;
      },
      gather(x, y) {
        autoCycle = false;
        mode = 'gather';
        const ring = [];
        for (let i = 0; i < nodes.length; i++) {
          const a = (i / nodes.length) * Math.PI * 2;
          const rad = 70 + (i % 4) * 16;
          ring.push({ x: x + Math.cos(a) * rad, y: y + Math.sin(a) * rad * 0.62 });
        }
        targets = ring;
        modeUntil = performance.now() + 2600;
      },
      followPath(points) {
        if (!points || points.length < 2) return;
        autoCycle = false;
        mode = 'path';
        targets = resamplePath(points, nodes.length);
        modeUntil = performance.now() + 5000;
      },
    };
  }

  function init() {
    api = create();
    global.NexusParticles = api || {
      morphTo() {}, release() {}, gather() {}, followPath() {},
    };
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})(window);
