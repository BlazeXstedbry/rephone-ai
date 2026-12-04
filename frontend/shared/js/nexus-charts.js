/**
 * REPHONE AI — NEXUS LUXURY | Chart System
 * Art-directed, data-driven SVG charts. Rendered at measured pixel width so
 * labels stay readable at every breakpoint.
 *
 *   NexusCharts.mount(el, spec) -> { update, destroy, refresh }
 *   spec.kind: 'line' | 'scatter' | 'bars' | 'waterfall'
 *
 * Always: axes, units, ticks, legend, custom tooltip, keyboard navigation,
 * responsive re-render, optional particle trail along the active trajectory.
 * The renderer never invents values: it plots exactly the data it is given.
 */
(function (global) {
  'use strict';

  const reduceMotion =
    typeof global.matchMedia === 'function' &&
    global.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const instances = new WeakMap();

  // ---------------------------------------------------------------------------
  // Formatting helpers
  // ---------------------------------------------------------------------------

  function inr(v) {
    const n = Math.round(v);
    return '₹' + n.toLocaleString('en-IN');
  }

  function inrCompact(v) {
    const abs = Math.abs(v);
    if (abs >= 1e7) return '₹' + (v / 1e7).toFixed(abs >= 1e8 ? 0 : 1) + 'Cr';
    if (abs >= 1e5) return '₹' + (v / 1e5).toFixed(abs >= 1e6 ? 0 : 1) + 'L';
    if (abs >= 1e3) return '₹' + Math.round(v / 1e3) + 'k';
    return '₹' + Math.round(v);
  }

  function axisDefault(v) {
    const abs = Math.abs(v);
    if (abs >= 1e6) return (v / 1e6).toFixed(1) + 'M';
    if (abs >= 1e3) return (v / 1e3).toFixed(abs >= 1e4 ? 0 : 1) + 'k';
    return String(Math.round(v * 10) / 10);
  }

  function escapeText(s) {
    return String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  }

  // ---------------------------------------------------------------------------
  // Tooltip singleton
  // ---------------------------------------------------------------------------

  let tipEl = null;
  function tip() {
    if (!tipEl) {
      tipEl = document.createElement('div');
      tipEl.className = 'nx-chart-tip';
      tipEl.setAttribute('role', 'status');
      tipEl.setAttribute('aria-live', 'polite');
      document.body.appendChild(tipEl);
    }
    return tipEl;
  }

  function showTip(html, x, y) {
    const t = tip();
    t.innerHTML = html;
    t.classList.add('is-visible');
    const r = t.getBoundingClientRect();
    let left = x + 16;
    let top = y - r.height - 14;
    if (left + r.width > global.innerWidth - 12) left = x - r.width - 16;
    if (left < 12) left = 12;
    if (top < 12) top = y + 18;
    if (top + r.height > global.innerHeight - 12) top = global.innerHeight - r.height - 12;
    t.style.left = left + 'px';
    t.style.top = top + 'px';
  }

  function hideTip() {
    if (tipEl) tipEl.classList.remove('is-visible');
  }

  // ---------------------------------------------------------------------------
  // Mount
  // ---------------------------------------------------------------------------

  function mount(el, initialSpec) {
    if (!el) return null;
    let spec = initialSpec;
    let hidden = new Set();
    let width = 0;
    let activeIndex = -1;
    let built = null;
    let animating = true;

    el.classList.add('nx-chart');

    function darkMode() {
      if (typeof spec.dark === 'boolean') return spec.dark;
      return !!el.closest('.nx-glass-dark, .nx-universe-dark, .nx-holo, .nx-device-screen');
    }

    function theme() {
      const dark = darkMode();
      return {
        dark,
        text: dark ? 'rgba(251,248,243,0.66)' : '#5D616B',
        strong: dark ? '#FBF8F3' : '#171B24',
        grid: dark ? 'rgba(255,255,255,0.09)' : 'rgba(23,27,36,0.08)',
        axis: dark ? 'rgba(255,255,255,0.18)' : 'rgba(23,27,36,0.16)',
        surface: dark ? 'rgba(255,255,255,0.06)' : 'rgba(23,27,36,0.04)',
        legend: dark ? '#D8D2C6' : '#4A4E58',
      };
    }

    function seriesVisible(s) {
      return !hidden.has(s.name);
    }

    function allPoints() {
      const pts = [];
      spec.series.forEach((s) => {
        if (!seriesVisible(s)) return;
        (s.data || []).forEach((d) => pts.push(d));
      });
      return pts;
    }

    function niceTicks(min, max, count) {
      if (min === max) { max = min + 1; }
      const raw = (max - min) / (count || 5);
      const mag = Math.pow(10, Math.floor(Math.log10(raw)));
      const norm = raw / mag;
      const step = (norm >= 7.5 ? 10 : norm >= 3.5 ? 5 : norm >= 1.5 ? 2 : 1) * mag;
      const start = Math.floor(min / step) * step;
      const end = Math.ceil(max / step) * step;
      const out = [];
      for (let v = start; v <= end + step * 0.001; v += step) out.push(Math.round(v * 1e6) / 1e6);
      return out;
    }

    function buildDataModel() {
      const kind = spec.kind || 'line';
      const visible = spec.series.filter(seriesVisible);
      const s0 = visible[0] || spec.series[0];

      if (kind === 'bars' || kind === 'waterfall') {
        const cats = spec.categories || (s0.data || []).map((d) => d.label);
        let min = 0;
        let max = 0;
        if (kind === 'waterfall') {
          let run = 0;
          (s0.data || []).forEach((d) => {
            if (d.total) { run = d.value; }
            else run += d.value;
            max = Math.max(max, run);
            min = Math.min(min, run);
          });
          max = Math.max(max, (s0.data || []).reduce((a, d) => Math.max(a, d.total ? d.value : 0), 0));
        } else {
          visible.forEach((s) => (s.data || []).forEach((d) => {
            const val = Number(d.y);
            if (!Number.isFinite(val)) return;
            max = Math.max(max, val);
            min = Math.min(min, val);
          }));
        }
        return { kind, cats, series: visible, min, max };
      }

      let minX = Infinity;
      let maxX = -Infinity;
      let minY = Infinity;
      let maxY = -Infinity;
      visible.forEach((s) => (s.data || []).forEach((d) => {
        const vx = Number(d.x);
        const vy = Number(d.y);
        if (!Number.isFinite(vx) || !Number.isFinite(vy)) return;
        minX = Math.min(minX, vx);
        maxX = Math.max(maxX, vx);
        minY = Math.min(minY, vy);
        maxY = Math.max(maxY, vy);
      }));
      if (!isFinite(minX)) { minX = 0; maxX = 1; minY = 0; maxY = 1; }

      const xMin = spec.x && spec.x.min !== undefined ? spec.x.min : minX;
      const xMax = spec.x && spec.x.max !== undefined ? spec.x.max : maxX;
      let yMin = spec.y && spec.y.min !== undefined ? spec.y.min : minY;
      let yMax = spec.y && spec.y.max !== undefined ? spec.y.max : maxY;
      if (spec.zero) yMin = Math.min(0, yMin);
      if (yMin === yMax) { yMin -= 1; yMax += 1; }

      return { kind, minX, maxX, minY, maxY, xMin, xMax, yMin, yMax };
    }

    function render() {
      const measured = el.clientWidth || el.getBoundingClientRect().width;
      if (!measured) { width = 640; } else { width = Math.round(measured); }
      const W = Math.max(300, width);
      const compact = W < 560;
      const H = spec.height || (compact ? 250 : 330);

      const t = theme();
      const model = buildDataModel();
      const kind = model.kind;

      const pad = {
        l: compact ? 46 : 62,
        r: compact ? 14 : 22,
        t: spec.annotations ? 30 : 18,
        b: 56,
      };

      // ---- y domain / ticks ----
      let yTicks;
      if (spec.y && spec.y.ticks) yTicks = spec.y.ticks;
      else if (kind === 'waterfall' || kind === 'bars') {
        const lo = Math.min(0, model.min);
        const hi = Math.max(0, model.max) || 1;
        yTicks = niceTicks(lo, hi, compact ? 4 : 5);
      } else {
        yTicks = niceTicks(model.yMin, model.yMax, compact ? 4 : 5);
      }
      const yLo = Math.min.apply(null, yTicks);
      const yHi = Math.max.apply(null, yTicks);
      const yScale = (v) => H - pad.b - ((v - yLo) / (yHi - yLo || 1)) * (H - pad.t - pad.b);

      // ---- x domain ----
      let xScale;
      let xTicks;
      if (kind === 'bars' || kind === 'waterfall') {
        const n = model.cats.length || 1;
        const plotW = W - pad.l - pad.r;
        const band = plotW / n;
        xScale = (i) => pad.l + band * (i + 0.5);
        xTicks = model.cats.map((c, i) => ({ label: c, x: xScale(i) }));
      } else {
        const xTicksSrc = (spec.x && spec.x.ticks) ||
          niceTicks(model.xMin, model.xMax, compact ? 4 : 6).filter((v) => v >= model.xMin && v <= model.xMax);
        const xLo = spec.x && spec.x.min !== undefined ? spec.x.min : Math.min.apply(null, xTicksSrc);
        const xHi = spec.x && spec.x.max !== undefined ? spec.x.max : Math.max.apply(null, xTicksSrc);
        xScale = (v) => pad.l + ((v - xLo) / (xHi - xLo || 1)) * (W - pad.l - pad.r);
        xTicks = xTicksSrc.map((v) => ({ label: (spec.x && spec.x.format ? spec.x.format(v) : String(v)), x: xScale(v) }));
      }

      const yFmt = (spec.y && spec.y.format) || axisDefault;
      const xLabel = (spec.x && spec.x.label) || '';
      const yLabel = (spec.y && spec.y.label) || '';

      const uid = 'nxc' + Math.random().toString(36).slice(2, 8);
      const parts = [];
      parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' +
        escapeText(spec.title ? spec.title + (spec.subtitle ? '. ' + spec.subtitle : '') : 'Data chart') + '">');

      // defs: area gradients per series
      parts.push('<defs>');
      spec.series.forEach((s, i) => {
        if (s.kind === 'area' || s.area) {
          parts.push('<linearGradient id="' + uid + '-g' + i + '" x1="0" y1="0" x2="0" y2="1">' +
            '<stop offset="0%" stop-color="' + s.color + '" stop-opacity="0.34"/>' +
            '<stop offset="100%" stop-color="' + s.color + '" stop-opacity="0.02"/>' +
            '</linearGradient>');
        }
      });
      parts.push('<clipPath id="' + uid + '-clip"><rect x="' + pad.l + '" y="' + (pad.t - 8) +
        '" width="' + (W - pad.l - pad.r) + '" height="' + (H - pad.t - pad.b + 12) + '"/></clipPath>');
      parts.push('</defs>');

      // band (confidence / fair range)
      if (spec.band && kind !== 'bars' && kind !== 'waterfall') {
        const bh = Math.abs(yScale(spec.band.to) - yScale(spec.band.from));
        const by = Math.min(yScale(spec.band.from), yScale(spec.band.to));
        parts.push('<rect x="' + pad.l + '" y="' + by + '" width="' + (W - pad.l - pad.r) +
          '" height="' + bh + '" fill="' + (spec.band.color || '#E6F6EE') + '" opacity="' +
          (spec.band.opacity || 0.5) + '" rx="6"/>');
        if (spec.band.label) {
          parts.push('<text class="nx-axis-text" x="' + (W - pad.r - 6) + '" y="' + (by + 13) +
            '" text-anchor="end" fill="' + t.text + '">' + escapeText(spec.band.label) + '</text>');
        }
      }

      // y grid + labels
      yTicks.forEach((v) => {
        const y = yScale(v);
        parts.push('<line class="nx-grid-line" x1="' + pad.l + '" y1="' + y + '" x2="' + (W - pad.r) +
          '" y2="' + y + '" stroke="' + t.grid + '" stroke-width="1"/>');
        parts.push('<text class="nx-axis-text" x="' + (pad.l - 9) + '" y="' + (y + 3.5) +
          '" text-anchor="end" fill="' + t.text + '">' + escapeText(yFmt(v)) + '</text>');
      });

      // x axis line + labels
      parts.push('<line x1="' + pad.l + '" y1="' + (H - pad.b) + '" x2="' + (W - pad.r) +
        '" y2="' + (H - pad.b) + '" stroke="' + t.axis + '" stroke-width="1"/>');

      const maxLabels = compact ? 5 : 8;
      const stride = Math.ceil(xTicks.length / maxLabels);
      xTicks.forEach((tk, i) => {
        if (i % stride !== 0 && i !== xTicks.length - 1) return;
        parts.push('<line x1="' + tk.x + '" y1="' + (H - pad.b) + '" x2="' + tk.x + '" y2="' +
          (H - pad.b + 4) + '" stroke="' + t.axis + '" stroke-width="1"/>');
        parts.push('<text class="nx-axis-text" x="' + tk.x + '" y="' + (H - pad.b + 18) +
          '" text-anchor="middle" fill="' + t.text + '">' + escapeText(tk.label) + '</text>');
      });

      // axis titles (units)
      if (xLabel) {
        parts.push('<text class="nx-axis-title" x="' + ((pad.l + (W - pad.r)) / 2) + '" y="' + (H - 10) +
          '" text-anchor="middle" fill="' + t.text + '">' + escapeText(xLabel) + '</text>');
      }
      if (yLabel) {
        parts.push('<text class="nx-axis-title" transform="rotate(-90 12 ' + (H / 2) + ')" x="12" y="' +
          (H / 2) + '" text-anchor="middle" fill="' + t.text + '">' + escapeText(yLabel) + '</text>');
      }

      parts.push('<g clip-path="url(#' + uid + '-clip)">');

      // ---- series rendering ----
      if (kind === 'line' || kind === 'scatter') {
        spec.series.forEach((s, si) => {
          if (!seriesVisible(s) || s.kind === 'band') return;
          if (!s.data || !s.data.length) return;
          const pts = s.data
            .filter((d) => Number.isFinite(Number(d.x)) && Number.isFinite(Number(d.y)))
            .map((d) => ({ x: xScale(Number(d.x)), y: yScale(Number(d.y)), raw: d }));
          if (!pts.length) return;
          const pathD = pts.map((p, i) => (i ? 'L' : 'M') + p.x.toFixed(2) + ' ' + p.y.toFixed(2)).join(' ');
          if (s.kind === 'area' || s.area) {
            const base = yScale(Math.max(yLo, 0));
            parts.push('<path d="' + pathD + ' L' + pts[pts.length - 1].x.toFixed(2) + ' ' + base +
              ' L' + pts[0].x.toFixed(2) + ' ' + base + ' Z" fill="url(#' + uid + '-g' + si + ')" opacity="0.9"/>');
          }
          if (s.kind !== 'points' && s.kind !== 'scatter') {
            parts.push('<path d="' + pathD + '" fill="none" stroke="' + s.color + '" stroke-width="' +
              (s.width || 2.6) + '" stroke-linecap="round" stroke-linejoin="round"' +
              (s.dash ? ' stroke-dasharray="' + s.dash + '"' : '') +
              (animating && !reduceMotion ? ' class="nx-chart__draw"' : '') + '/>');
          }
          if (s.kind === 'points' || s.kind === 'scatter' || s.dots) {
            pts.forEach((p) => {
              parts.push('<circle cx="' + p.x.toFixed(2) + '" cy="' + p.y.toFixed(2) + '" r="' +
                (s.dotR || (kind === 'scatter' ? 5 : 3.4)) + '" fill="' + s.color +
                '" fill-opacity="' + (kind === 'scatter' ? 0.78 : 1) +
                '" stroke="' + (t.dark ? '#10141C' : '#FFFDF9') + '" stroke-width="1.3"/>');
            });
          }
        });
      } else if (kind === 'bars') {
        const band = (W - pad.l - pad.r) / (model.cats.length || 1);
        const visSeries = spec.series.filter(seriesVisible);
        const nSeries = Math.max(1, visSeries.length);
        const groupWidth = Math.min(64, band * (spec.barWidth || (nSeries > 1 ? 0.72 : 0.52)));
        const gap = nSeries > 1 ? Math.min(6, groupWidth * 0.12) : 0;
        const bw = Math.max(3, (groupWidth - gap * (nSeries - 1)) / nSeries);
        visSeries.forEach((s, si) => {
          (s.data || []).forEach((d, i) => {
            const val = Number(d.y);
            if (!Number.isFinite(val)) return;
            const y0 = yScale(0);
            const y1 = yScale(val);
            const bh = Math.max(1.5, Math.abs(y1 - y0));
            const groupStart = pad.l + band * i + (band - groupWidth) / 2;
            const x = groupStart + si * (bw + gap);
            parts.push('<rect x="' + x.toFixed(2) + '" y="' + Math.min(y0, y1).toFixed(2) + '" width="' +
              bw.toFixed(2) + '" height="' + bh.toFixed(2) + '" rx="' + Math.min(5, bw / 3) +
              '" fill="' + (d.color || s.color) + '" opacity="' + (d.opacity || 0.92) + '"/>');
          });
        });
      } else if (kind === 'waterfall') {
        const s = spec.series[0];
        const band = (W - pad.l - pad.r) / (model.cats.length || 1);
        let run = 0;
        const bars = [];
        s.data.forEach((d, i) => {
          let from;
          let to;
          if (d.total) { from = 0; to = d.value; run = d.value; }
          else { from = run; to = run + d.value; run = to; }
          bars.push({ d, from, to, i });
        });
        bars.forEach((b) => {
          const bw = Math.min(64, band * 0.58);
          const x = pad.l + band * b.i + (band - bw) / 2;
          const yTop = yScale(Math.max(b.from, b.to));
          const yBot = yScale(Math.min(b.from, b.to));
          const color = b.d.color || (b.to >= b.from ? '#087D5A' : '#BD244C');
          parts.push('<rect x="' + x.toFixed(2) + '" y="' + yTop.toFixed(2) + '" width="' + bw.toFixed(2) +
            '" height="' + Math.max(2, yBot - yTop).toFixed(2) + '" rx="4" fill="' + color +
            '" opacity="0.92"/>');
          if (b.i < bars.length - 1) {
            const nx2 = pad.l + band * (b.i + 1) + (band - bw) / 2;
            parts.push('<line x1="' + (x + bw).toFixed(2) + '" y1="' + yScale(b.to).toFixed(2) +
              '" x2="' + nx2.toFixed(2) + '" y2="' + yScale(b.to).toFixed(2) +
              '" stroke="' + t.axis + '" stroke-dasharray="3 3"/>');
          }
          parts.push('<text class="nx-axis-text" x="' + (x + bw / 2).toFixed(2) + '" y="' +
            (yTop - 6).toFixed(2) + '" text-anchor="middle" fill="' + t.strong + '" font-weight="600">' +
            escapeText((b.d.value >= 0 ? '+' : '−') + (spec.y && spec.y.format ? spec.y.format(Math.abs(b.d.value)) : inrCompact(Math.abs(b.d.value)))) +
            '</text>');
        });
      }

      parts.push('</g>');

      // zero line
      if (spec.zero && yLo < 0 && yHi > 0) {
        parts.push('<line x1="' + pad.l + '" y1="' + yScale(0) + '" x2="' + (W - pad.r) + '" y2="' +
          yScale(0) + '" stroke="' + t.axis + '" stroke-width="1.2"/>');
      }

      // annotations
      (spec.annotations || []).forEach((a) => {
        const x = kind === 'bars' || kind === 'waterfall' ? pad.l : xScale(a.x);
        const y = yScale(a.y);
        const ax = x + (a.dx || 0);
        const ay = y + (a.dy || 0);
        if (a.leader !== false) {
          parts.push('<line x1="' + x + '" y1="' + y + '" x2="' + ax + '" y2="' + (ay + 4) +
            '" stroke="' + (a.color || t.axis) + '" stroke-width="1" stroke-dasharray="2 3"/>');
          parts.push('<circle cx="' + x + '" cy="' + y + '" r="3.2" fill="' + (a.color || t.strong) + '"/>');
        }
        parts.push('<text class="nx-axis-text" x="' + ax + '" y="' + ay + '" text-anchor="' +
          (a.anchor || 'middle') + '" fill="' + (a.color || t.text) + '" font-weight="600">' +
          escapeText(a.text) + '</text>');
      });

      // interaction overlay
      parts.push('<line id="' + uid + '-cross" x1="0" y1="' + pad.t + '" x2="0" y2="' + (H - pad.b) +
        '" stroke="' + (t.dark ? 'rgba(242,217,167,0.42)' : 'rgba(23,27,36,0.22)') +
        '" stroke-dasharray="3 4" opacity="0" pointer-events="none"/>');
      parts.push('<g id="' + uid + '-active" pointer-events="none"></g>');
      const overlayRoles = 'tabindex="0" role="application" aria-label="' +
        escapeText((spec.title || 'Chart') + '. Use arrow keys to inspect values, Escape to exit.') + '"';
      parts.push('<rect class="nx-hit" ' + overlayRoles + ' x="' + pad.l + '" y="' + pad.t +
        '" width="' + (W - pad.l - pad.r) + '" height="' + (H - pad.t - pad.b) +
        '" fill="transparent"/>');
      parts.push('</svg>');

      el.innerHTML =
        '<div class="nx-chart__head">' +
          '<div>' +
            (spec.title ? '<div class="nx-chart__title" style="color:' + t.strong + '">' + escapeText(spec.title) + '</div>' : '') +
            (spec.subtitle ? '<div class="nx-chart__sub" style="color:' + t.text + '">' + escapeText(spec.subtitle) + '</div>' : '') +
          '</div>' +
          (spec.note ? '<span class="nx-status nx-status--ok">' + escapeText(spec.note) + '</span>' : '') +
        '</div>' +
        '<div class="nx-chart__plot">' + parts.join('') + '</div>' +
        '<ul class="nx-chart__legend">{legend}</ul>'.replace('{legend}', spec.series.map((s) =>
          '<li><button type="button" data-series="' + escapeText(s.name) + '" aria-pressed="' + seriesVisible(s) + '" style="color:' + t.legend + '">' +
            '<span class="nx-chart__swatch" style="background:' + s.color + '"></span>' + escapeText(s.name) +
          '</button></li>').join(''));

      built = { W, H, pad, xScale, yScale, model, t, uid };

      // Wire interactions
      const svg = el.querySelector('svg');
      const cross = el.querySelector('#' + uid + '-cross');
      const active = el.querySelector('#' + uid + '-active');
      const hit = el.querySelector('.nx-hit');

      function pointsFor(index) {
        const out = [];
        spec.series.forEach((s) => {
          if (!seriesVisible(s)) return;
          if (kind === 'bars' || kind === 'waterfall') {
            const d = s.data[index];
            if (d) out.push({ name: s.name, color: s.color, value: d.y !== undefined ? d.y : d.value, label: d.label, x: xScale(index), y: yScale(d.y !== undefined ? d.y : d.value) });
          } else {
            const d = s.data[index];
            if (d) out.push({ name: s.name, color: s.color, value: d.y, x: xScale(d.x), y: yScale(d.y), xRaw: d.x, label: d.label });
          }
        });
        return out;
      }

      function activate(index, clientX, clientY, viaKeyboard) {
        const visible = spec.series.filter(seriesVisible);
        const ref = visible[0];
        if (!ref) return;
        const data = ref.data || [];
        if (!data.length) return;
        index = Math.max(0, Math.min(data.length - 1, index));
        activeIndex = index;
        const pts = pointsFor(index);
        if (!pts.length) return;

        const svgRect = svg.getBoundingClientRect();
        const focal = pts[0];
        const px = svgRect.left + focal.x;
        const py = svgRect.top + focal.y;

        cross.setAttribute('x1', focal.x);
        cross.setAttribute('x2', focal.x);
        cross.setAttribute('opacity', '1');

        active.innerHTML = pts.map((p) =>
          '<circle cx="' + p.x + '" cy="' + p.y + '" r="4.6" fill="' + p.color +
          '" stroke="#FFFDF9" stroke-width="2"/>').join('');

        const xLabel = kind === 'bars' || kind === 'waterfall'
          ? pts[0].label
          : (spec.x && spec.x.tooltip ? spec.x.tooltip(focal.xRaw) : (spec.x && spec.x.format ? spec.x.format(focal.xRaw) : focal.xRaw));
        const rows = pts.map((p) => {
          const val = kind === 'waterfall' && p.value < 0
            ? '−' + (spec.y && spec.y.tooltip ? spec.y.tooltip(Math.abs(p.value)) : inr(Math.abs(p.value)))
            : (spec.y && spec.y.tooltip ? spec.y.tooltip(p.value) : inr(p.value));
          return '<div class="nx-chart-tip__row"><span class="nx-chart-tip__key"><span class="nx-chart-tip__dot" style="background:' +
            p.color + '"></span>' + escapeText(p.name) + '</span><span>' + escapeText(val) + '</span></div>';
        }).join('');

        showTip('<div class="nx-chart-tip__x">' + escapeText(xLabel) + '</div>' + rows, clientX || px, clientY || py);

        if (spec.particleTrail !== false && global.NexusParticles && !viaKeyboard) {
          const trail = pts.filter((p) => p.name === ref.name).map((p) => ({
            x: svgRect.left + p.x,
            y: svgRect.top + p.y,
          }));
          if (trail.length > 1) global.NexusParticles.followPath(trail);
        }
      }

      function deactivate() {
        activeIndex = -1;
        cross.setAttribute('opacity', '0');
        active.innerHTML = '';
        hideTip();
        if (global.NexusParticles) global.NexusParticles.release();
      }

      function indexFromEvent(e) {
        const rect = svg.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const data = (spec.series.find(seriesVisible) || spec.series[0]).data || [];
        if (kind === 'bars' || kind === 'waterfall') {
          const band = (W - pad.l - pad.r) / (data.length || 1);
          return Math.max(0, Math.min(data.length - 1, Math.floor((x - pad.l) / band)));
        }
        if (kind === 'scatter') {
          let best = 0;
          let bestD = Infinity;
          const ref = spec.series.find(seriesVisible) || spec.series[0];
          ref.data.forEach((d, i) => {
            const dx = xScale(d.x) - x;
            const dy = yScale(d.y) - (e.clientY - rect.top);
            const dd = dx * dx + dy * dy;
            if (dd < bestD) { bestD = dd; best = i; }
          });
          return best;
        }
        let best = 0;
        let bestD = Infinity;
        data.forEach((d, i) => {
          const dd = Math.abs(xScale(d.x) - x);
          if (dd < bestD) { bestD = dd; best = i; }
        });
        return best;
      }

      hit.addEventListener('pointermove', (e) => {
        activate(indexFromEvent(e), e.clientX, e.clientY);
      });
      hit.addEventListener('pointerleave', deactivate);
      hit.addEventListener('blur', deactivate);
      hit.addEventListener('keydown', (e) => {
        const len = ((spec.series.find(seriesVisible) || spec.series[0]).data || []).length;
        if (e.key === 'ArrowRight') { e.preventDefault(); activate(activeIndex + 1 <= 0 ? 0 : activeIndex + 1, 0, 0, true); }
        else if (e.key === 'ArrowLeft') { e.preventDefault(); activate(Math.max(0, activeIndex <= 0 ? 0 : activeIndex - 1), 0, 0, true); }
        else if (e.key === 'Escape') deactivate();
        else if (e.key === 'Home') { e.preventDefault(); activate(0, 0, 0, true); }
        else if (e.key === 'End') { e.preventDefault(); activate(len - 1, 0, 0, true); }
      });

      el.querySelectorAll('.nx-chart__legend button').forEach((btn) => {
        btn.addEventListener('click', () => {
          const name = btn.getAttribute('data-series');
          if (hidden.has(name)) hidden.delete(name);
          else {
            if (spec.series.filter(seriesVisible).length <= 1) return;
            hidden.add(name);
          }
          animating = false;
          render();
          deactivate();
        });
      });

      // measure path lengths for the draw animation
      if (!reduceMotion) {
        el.querySelectorAll('.nx-chart__draw').forEach((p) => {
          try {
            const len = p.getTotalLength();
            p.style.setProperty('--nx-len', len.toFixed(0));
          } catch (err) { /* non-path fallback */ }
        });
      }
      animating = false;
    }

    function resizeGuard() {
      const w = el.clientWidth;
      if (!w || Math.abs(w - width) < 8) return;
      const prevHidden = new Set(hidden);
      hidden = prevHidden;
      render();
    }

    render();

    const ro = typeof ResizeObserver !== 'undefined'
      ? new ResizeObserver(() => {
          if (ro._t) clearTimeout(ro._t);
          ro._t = setTimeout(resizeGuard, 140);
        })
      : null;
    if (ro) ro.observe(el);

    const inst = {
      update(next) {
        spec = Object.assign({}, spec, next);
        animating = false;
        render();
      },
      refresh() { render(); },
      destroy() { if (ro) ro.disconnect(); hideTip(); el.innerHTML = ''; },
    };
    instances.set(el, inst);
    return inst;
  }

  global.NexusCharts = {
    mount,
    inr,
    inrCompact,
    axisDefault,
    get: (el) => instances.get(el),
  };
})(window);
