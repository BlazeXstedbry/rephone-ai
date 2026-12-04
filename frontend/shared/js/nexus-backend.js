/**
 * RePhone AI — Unified Database + ML Frontend Connectors (NEXUS)
 * Connects all 11 standalone HTML screens to FastAPI + SQLAlchemy + SciPy/NumPy/RandomForest
 * and mounts every NexusCharts visualisation with genuine backend data.
 *
 * Load order requirement: api.js -> nexus-charts.js -> nexus-backend.js
 * No pricing formula is hardcoded here: every number comes from a FastAPI response.
 */
(function (global) {
  'use strict';
  var api = global.RePhoneAPI;
  if (!api) return;

  // -------------------------------------------------------------------------
  // Palette (NEXUS Refined Luxury Jewel, Metallic & Ivory)
  // -------------------------------------------------------------------------
  var C = {
    ruby: '#A91F42', deepCrimson: '#751B35', coral: '#F05D63', burgundy: '#4F172A',
    tangerine: '#E87448', champagne: '#EAD5A6', gold: '#C9A45A', silver: '#DDE1E4',
    sapphire: '#164F9B', ocean: '#102F50', cobalt: '#286CBB',
    turquoise: '#25B8B0', teal: '#126D68', aqua: '#80DDD0',
    emerald: '#0D8563', jade: '#25B8B0', mint: '#80DDD0',
    rose: '#F09AB4', burnt: '#9E3A18', ink: '#171B24',
  };
  var BRAND_COLORS = [C.ruby, C.sapphire, C.turquoise, C.gold, C.coral, C.cobalt, C.teal, C.emerald, C.aqua, C.deepCrimson, '#8C6BB1'];

  // -------------------------------------------------------------------------
  // Helpers
  // -------------------------------------------------------------------------
  var debounceTimers = {};
  function debounce(key, fn, delay) {
    clearTimeout(debounceTimers[key]);
    debounceTimers[key] = setTimeout(fn, delay || 150);
  }

  function $(id) { return document.getElementById(id); }
  function setText(id, text) { var el = $(id); if (el) el.textContent = text; }
  function setHTML(id, html) { var el = $(id); if (el) el.innerHTML = html; }
  function val(id, fallback) { var el = $(id); return el ? el.value : fallback; }
  function fin(v) { var n = Number(v); return Number.isFinite(n) ? n : null; }
  function esc(s) {
    return String(s === undefined || s === null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function fmtINR(v, dec) { return api.formatINR(v, dec); }
  function signedINR(v) {
    var n = fin(v);
    if (n === null) return '—';
    return (n >= 0 ? '+' : '−') + fmtINR(Math.abs(n));
  }
  function pct(v, d) { var n = fin(v); return n === null ? '—' : n.toFixed(d === undefined ? 1 : d) + '%'; }
  function compactINR(v) {
    return global.NexusCharts ? global.NexusCharts.inrCompact(v) : fmtINR(v);
  }

  /** Remove any point whose x or y is non-finite so NaN/Infinity never reach a chart. */
  function cleanXY(arr) {
    return (arr || []).filter(function (d) { return fin(d.x) !== null && fin(d.y) !== null; });
  }
  function cleanBars(arr) {
    return (arr || []).filter(function (d) { return fin(d.y) !== null; });
  }

  /** Mount or update a NexusCharts instance; renders an honest empty state when no data. */
  function chart(id, spec) {
    var el = $(id);
    if (!el) return null;
    if (!global.NexusCharts) {
      el.innerHTML = '<p class="font-mono text-xs text-ruby p-4">Chart engine (nexus-charts.js) failed to load.</p>';
      return null;
    }
    var hasData = (spec.series || []).some(function (s) { return s.data && s.data.length; });
    if (!hasData) {
      emptyChart(id, spec.emptyText || 'No data available for this selection.');
      return null;
    }
    var inst = global.NexusCharts.get(el);
    if (inst && el.querySelector('svg')) {
      inst.update(spec);
      return inst;
    }
    if (inst) inst.destroy();
    el.innerHTML = '';
    return global.NexusCharts.mount(el, spec);
  }

  function emptyChart(id, msg) {
    var el = $(id);
    if (!el) return;
    if (global.NexusCharts) {
      var inst = global.NexusCharts.get(el);
      if (inst) inst.destroy();
    }
    el.innerHTML =
      '<div class="flex flex-col items-center justify-center text-center gap-2 py-12 px-4 rounded-[18px] border border-dashed border-current/20 opacity-80">' +
      '<span class="material-symbols-outlined text-2xl" aria-hidden="true">query_stats</span>' +
      '<p class="font-mono text-[11.5px]">' + esc(msg) + '</p></div>';
  }

  function remount(id, spec) {
    var el = $(id);
    if (!el || !global.NexusCharts) return chart(id, spec);
    var inst = global.NexusCharts.get(el);
    if (inst) inst.destroy();
    el.innerHTML = '';
    return chart(id, spec);
  }

  // -------------------------------------------------------------------------
  // Status banner with distinct states
  // loading | ok | empty | missing_model | db_unavailable | network_error | invalid_response | error
  // -------------------------------------------------------------------------
  function ensureBanner() {
    var banner = $('nx-api-banner');
    if (banner) return banner;
    var main = document.querySelector('main');
    if (!main) return null;
    banner = document.createElement('div');
    banner.id = 'nx-api-banner';
    banner.setAttribute('role', 'status');
    banner.setAttribute('aria-live', 'polite');
    banner.style.position = 'relative';
    banner.style.zIndex = '25';
    var shell = main.querySelector('.nx-trizone') ? main : main;
    shell.insertBefore(banner, shell.firstChild);
    return banner;
  }

  function classifyError(err) {
    var status = err && err.status;
    if (status === 0) return 'network_error';
    if (status === 503) return 'missing_model';
    if (status === 500 && /database|sqlite|sql/i.test(err.message || '')) return 'db_unavailable';
    if (status === 422) return 'invalid_input';
    return 'error';
  }

  var STATUS_STYLE = {
    ok: 'border-emerald/30 bg-mint-surface/90 text-on-mint-surface',
    loading: 'border-gold/40 bg-warm-cream text-deep-ink',
    empty: 'border-gold/40 bg-champagne/70 text-deep-ink',
    missing_model: 'border-coral/45 bg-peach-surface text-deep-ink',
    db_unavailable: 'border-ruby/40 bg-ruby/15 text-ruby',
    network_error: 'border-ruby/40 bg-ruby/15 text-ruby',
    invalid_input: 'border-coral/45 bg-peach-surface text-deep-ink',
    invalid_response: 'border-ruby/40 bg-ruby/15 text-ruby',
    error: 'border-ruby/40 bg-ruby/15 text-ruby',
  };
  var STATUS_PREFIX = {
    missing_model: 'Model artifact missing — run backend/scripts/train_all.py. ',
    db_unavailable: 'Database unavailable. ',
    network_error: 'Backend unreachable. ',
    invalid_input: 'Invalid input. ',
    invalid_response: 'Unexpected API response. ',
  };

  function showStatus(kind, message, retryFn) {
    var banner = ensureBanner();
    if (!banner) return;
    banner.className = 'mb-4 mx-auto max-w-[1680px] rounded-md px-4 py-2.5 text-xs font-mono flex flex-wrap items-center justify-between gap-2 border ' +
      (STATUS_STYLE[kind] || STATUS_STYLE.error);
    banner.setAttribute('data-state', kind);
    banner.innerHTML = '';
    var span = document.createElement('span');
    span.textContent = (STATUS_PREFIX[kind] || '') + message;
    banner.appendChild(span);
    if (typeof retryFn === 'function') {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = 'Retry';
      btn.className = 'px-3 py-1 rounded-full bg-deep-ink text-warm-white text-xs font-semibold hover:bg-emerald transition';
      btn.onclick = retryFn;
      banner.appendChild(btn);
    }
  }
  function showError(err, retryFn) { showStatus(classifyError(err), err && err.message ? err.message : String(err), retryFn); }

  function require(obj, path) {
    var cur = obj;
    path.split('.').forEach(function (k) {
      if (cur === null || cur === undefined || !(k in cur)) {
        var e = new Error('Missing field "' + path + '" in API response.');
        e.status = -1;
        throw e;
      }
      cur = cur[k];
    });
    return cur;
  }

  function guard(fn, retry) {
    return fn().catch(function (err) {
      if (err && err.status === -1) showStatus('invalid_response', err.message, retry);
      else showError(err, retry);
    });
  }

  // Shared cached fetches
  var cache = {};
  function cached(key, loader) {
    if (!cache[key]) cache[key] = loader().catch(function (e) { delete cache[key]; throw e; });
    return cache[key];
  }
  function getFormulas() { return cached('formulas', function () { return api.get('/api/models/formulas'); }); }
  function getMetrics() { return cached('metrics', function () { return api.get('/api/models/metrics'); }); }
  function getDiagnostics() { return cached('diag', function () { return api.get('/api/models/diagnostics'); }); }

  var inrAxis = { format: function (v) { return compactINR(v); }, tooltip: function (v) { return fmtINR(v); } };

  // =========================================================================
  // 1. OVERVIEW
  // =========================================================================
  function initOverview() {
    async function loadSummary() {
      showStatus('loading', 'Connecting to RePhone AI FastAPI + Database (' + api.getBaseUrl() + ')…');
      var res = await Promise.all([api.get('/api/dataset/summary'), getMetrics(), api.get('/api/database/status'), getFormulas()]);
      var ds = res[0], metrics = res[1], dbStat = res[2], formulas = res[3];
      var olsTest = require(metrics, 'baseline.ols.held_out_test');
      var advTest = metrics.advanced && metrics.advanced.held_out_test;
      setText('ovRecordBadge', 'SQLite + FastAPI · ' + ds.row_count.toLocaleString('en-IN') + ' records');
      setText('ovBaseMae', fmtINR(olsTest.mae));
      if (advTest) setText('ovRfR2', advTest.r2.toFixed(3));
      setText('ovFormulaLine', 'SciPy OLS: ' + formulas.ols.equation);
      showStatus('ok',
        'Live FastAPI + ' + String(dbStat.dialect).toUpperCase() + ' · ' + ds.row_count.toLocaleString('en-IN') +
        ' synthetic records (' + dbStat.table_counts.phone_catalog + ' catalogue variants, Apache-2.0) · Baseline OLS R²=' +
        olsTest.r2.toFixed(3) + (advTest ? ' · RandomForest R²=' + advTest.r2.toFixed(3) : '') +
        ' (R² is regression goodness-of-fit, not accuracy)');
    }

    async function renderOverviewChart(age, storage) {
      var dep = await api.post('/api/depreciation', { age_years: 0, storage_gb: storage, additional_years: 5 });
      var ols = cleanXY(dep.ols_curve.map(function (p) { return { x: p.age_years, y: p.estimated_price_inr }; }));
      var gd = cleanXY(dep.gd_curve.map(function (p) { return { x: p.age_years, y: p.estimated_price_inr }; }));
      var cur = await api.post('/api/predict/basic', { age_years: age, storage_gb: storage });
      chart('overviewChart', {
        kind: 'line', title: 'Resale value vs. device age', subtitle: storage + ' GB · saved SciPy OLS & NumPy GD',
        x: { label: 'Device age (years)', format: function (v) { return v + 'y'; } },
        y: Object.assign({ label: 'Predicted resale (INR)' }, inrAxis), zero: true,
        series: [
          { name: 'SciPy OLS', color: C.coral, area: true, data: ols },
          { name: 'NumPy GD', color: C.turquoise, dash: '6 5', data: gd },
          { name: 'Selected device', color: C.ruby, kind: 'points', dotR: 6, data: [{ x: age, y: cur.ols.predicted_price_inr }] },
        ],
      });
      setText('ovChartSlopeNote', 'Learned slope ' + signedINR(cur.ols.raw_coefficients.b1_age_years) + ' per year · ' + storage + ' GB');
      return cur;
    }

    global.updateQuickConsole = function () {
      var age = parseFloat(val('quickAge', '1.5'));
      var storage = parseInt(val('quickStorage', '256'), 10);
      setText('quickAgeVal', age.toFixed(1) + ' yrs');
      setText('quickStorageVal', storage + ' GB');
      setText('heroAgeLabel', age.toFixed(1) + ' yrs');
      setText('heroStorageLabel', storage + ' GB');
      setText('quickPredicted', '…');
      debounce('overview_predict', function () {
        guard(async function () {
          var cur = await renderOverviewChart(age, storage);
          setText('quickPredicted', cur.ols.formatted_inr);
          setText('heroPhonePrice', cur.ols.formatted_inr);
        }, global.updateQuickConsole);
      }, 160);
    };

    guard(loadSummary, function () { guard(loadSummary); });
    global.updateQuickConsole();
  }

  // =========================================================================
  // 2. PRICE SIMULATOR
  // =========================================================================
  function initPriceSimulator() {
    var state = { selectedBrand: '', catalogPhones: [], modelVariants: [], selectedRegional: '', selectedPhone: null, customMode: false, lastBasic: null, lastAdvanced: null, modelVersion: 'v1.0.0', specReqSeq: 0, recalcSeq: 0 };

    function renderChipsetPanel(spec) {
      var pill = $('chipsetStatusPill');
      if (state.customMode) {
        var chip = val('customChipset', '').trim() || 'Not provided';
        if (pill) { pill.className = 'px-2 py-0.5 rounded-full bg-champagne text-deep-ink font-mono text-[10px] font-bold'; pill.textContent = 'User supplied · Unverified'; }
        setText('chipsetSpecTitle', chip);
        setText('chipsetSpecMeta', 'Custom manual specification · Kept strictly outside verified SQLite catalogue');
        setText('specCompletenessVal', 'Custom');
        return;
      }
      if (!spec) {
        if (pill) { pill.className = 'px-2 py-0.5 rounded-full bg-peach-surface text-on-peach-surface font-mono text-[10px] font-bold'; pill.textContent = 'Select variant'; }
        setText('chipsetSpecTitle', '—');
        setText('chipsetSpecMeta', 'Choose Brand → Model → Regional Variant → Storage/RAM');
        setText('specCompletenessVal', '—');
        return;
      }
      var status = spec.verification_status || 'unverified';
      var pillMap = {
        verified: ['px-2 py-0.5 rounded-full bg-mint-surface text-on-mint-surface font-mono text-[10px] font-bold', 'Verified'],
        source_available: ['px-2 py-0.5 rounded-full bg-champagne text-deep-ink font-mono text-[10px] font-bold', 'Source available'],
        pending_verification: ['px-2 py-0.5 rounded-full bg-champagne text-deep-ink font-mono text-[10px] font-bold', 'Pending verification'],
        conflicting: ['px-2 py-0.5 rounded-full bg-peach-surface text-ruby font-mono text-[10px] font-bold', 'Conflicting specs'],
        unavailable: ['px-2 py-0.5 rounded-full bg-peach-surface text-on-peach-surface font-mono text-[10px] font-bold', 'Unavailable'],
      };
      var ps = pillMap[status] || ['px-2 py-0.5 rounded-full bg-surface-muted text-deep-ink font-mono text-[10px] font-bold', status];
      if (pill) { pill.className = ps[0]; pill.textContent = ps[1] + (spec.has_conflicts ? ' (CSV conflict logged)' : ''); }
      setText('chipsetSpecTitle', spec.chipset_name ? ((spec.chipset_manufacturer || '') + ' · ' + spec.chipset_name) : 'Chipset unavailable (not fabricated)');
      setText('chipsetSpecMeta', (spec.chipset_family || 'SoC') + ' · Region: ' + (spec.regional_variant || 'Global') +
        (spec.battery_capacity_mah ? ' · ' + spec.battery_capacity_mah + ' mAh' : ''));
      setText('specCompletenessVal', (spec.completeness_pct !== undefined ? spec.completeness_pct + '%' : '—'));
      var link = $('specSourceLink');
      if (link && spec.source_url && /^https?:\/\//.test(spec.source_url)) {
        link.href = spec.source_url;
        link.textContent = 'OEM Spec Source ↗';
      }
    }

    async function loadValuationHistory() {
      try {
        var h = await api.get('/api/valuation/history', { limit: 12 });
        setText('historyCountBadge', h.total + ' saved');
        var list = $('valuationHistoryList');
        if (!list) return;
        if (!h.items.length) {
          list.innerHTML = '<p class="text-on-surface-variant">Click “Save to DB” to persist a valuation record.</p>';
          return;
        }
        list.innerHTML = h.items.map(function (item) {
          var title = ((item.brand || 'Custom') + ' ' + (item.model || 'Phone')).trim();
          return '<div class="py-2.5 flex items-center justify-between gap-2">' +
            '<div class="min-w-0"><p class="font-semibold text-deep-ink truncate">' + esc(title) + '</p>' +
            '<p class="font-mono text-[10px] text-on-surface-variant">' + esc(item.age_years) + 'y · ' + esc(item.storage_gb) + 'GB · ' + esc(item.condition || 'Good') + '</p></div>' +
            '<div class="text-right shrink-0"><p class="font-mono font-bold text-deep-teal">' + esc(item.scipy_ols_formatted) + '</p>' +
            (item.advanced_formatted ? '<p class="font-mono text-[10px] text-sapphire">RF ' + esc(item.advanced_formatted) + '</p>' : '') + '</div></div>';
        }).join('');
      } catch (_) { /* history is optional */ }
    }

    async function loadSideMetrics() {
      try {
        var m = await getMetrics();
        state.modelVersion = m.model_version || 'v1.0.0';
        setText('sideOlsMae', fmtINR(m.baseline.ols.held_out_test.mae));
        setText('sideGdMae', fmtINR(m.baseline.gradient_descent.held_out_test.mae));
        setText('sideR2', m.baseline.ols.held_out_test.r2.toFixed(4));
      } catch (_) {}
    }

    function syncStorageOptionsForVariants(variants) {
      var storEl = $('simStorageInput');
      var hintEl = $('simStorageHint');
      if (!storEl) return;
      if (state.customMode) {
        var manualTiers = [64, 128, 256, 512, 1024];
        var prev = storEl.value;
        storEl.innerHTML = manualTiers.map(function (gb) {
          return '<option value="' + gb + '">' + gb + ' GB</option>';
        }).join('');
        if (manualTiers.indexOf(parseInt(prev, 10)) !== -1) storEl.value = prev;
        else storEl.value = '128';
        if (hintEl) hintEl.textContent = 'Custom manual mode — arbitrary storage enabled (unverified)';
        return;
      }
      var seenStor = {};
      var validStorages = [];
      (variants || []).forEach(function (v) {
        if (v.storage_gb && !seenStor[v.storage_gb]) {
          seenStor[v.storage_gb] = true;
          validStorages.push(v.storage_gb);
        }
      });
      validStorages.sort(function (a, b) { return a - b; });
      if (!validStorages.length) {
        storEl.innerHTML = '<option value="">Unavailable</option>';
        if (hintEl) hintEl.textContent = 'No catalogue storage variants available for this selection';
        return;
      }
      storEl.innerHTML = validStorages.map(function (gb) {
        return '<option value="' + gb + '">' + gb + ' GB (Catalogue)</option>';
      }).join('');
      if (state.selectedPhone && seenStor[state.selectedPhone.storage_gb]) {
        storEl.value = String(state.selectedPhone.storage_gb);
      } else {
        storEl.value = String(validStorages[0]);
      }
      if (hintEl) {
        hintEl.textContent = 'Locked to ' + validStorages.length + ' verified storage option' + (validStorages.length > 1 ? 's' : '') + ' for this model';
      }
    }

    function renderSelectedPreview() {
      var p = state.selectedPhone;
      var storEl = $('simStorageInput');
      var storage = storEl && storEl.value ? parseInt(storEl.value, 10) : (p ? p.storage_gb : 128);
      if (state.customMode) {
        var cb = val('customBrand', '').trim() || 'Custom Brand';
        var cm = val('customModel', '').trim() || 'Custom Phone';
        var cc = val('customChipset', '').trim() || 'User-supplied / Unknown';
        var customRamVal = val('customRam', '').trim();
        setText('selectedPhoneBadge', 'Custom (Unverified): ' + cb + ' ' + cm);
        setText('previewBrand', cb); setText('previewModel', cm); setText('previewSupport', 'User supplied');
        setText('phoneStorage', storage + ' GB'); setText('previewRam', customRamVal ? (customRamVal + ' GB') : 'RAM specification unavailable');
        setText('previewProcessor', cc); setText('previewLaunch', '—');
        renderChipsetPanel(null);
      } else if (p) {
        var rowCount = p.sample_count || p.dataset_sample_count || 0;
        var rowLabel = rowCount ? (rowCount + ' DB rows') : 'Verified variant';
        setText('selectedPhoneBadge', p.display_name + (rowCount ? (' (' + rowCount + ' DB rows)') : ''));
        setText('previewBrand', p.brand); setText('previewModel', p.model + ' · ' + (p.regional_variant || 'Global'));
        setText('previewSupport', rowLabel);
        setText('phoneStorage', p.storage_gb + ' GB');
        setText('previewRam', p.ram_gb ? (p.ram_gb + ' GB') : 'RAM specification unavailable');
        setText('previewProcessor', p.chipset_name || p.processor || 'Unavailable');
        setText('previewLaunch', p.launch_year ? String(p.launch_year) : '—');
        if (storEl && Array.prototype.some.call(storEl.options, function (o) { return o.value === String(p.storage_gb); })) {
          storEl.value = String(p.storage_gb);
        }
        renderChipsetPanel(p);
      } else {
        setText('selectedPhoneBadge', 'No catalog phone selected');
        setText('previewRam', '—');
      }
    }

    function populateStorageRamSelect(region) {
      var variantEl = $('variantSelect');
      if (!variantEl) return;
      var filtered = state.modelVariants.filter(function (v) { return !region || v.regional_variant === region; });
      if (!filtered.length) {
        variantEl.innerHTML = '<option value="">No variants in region</option>';
        state.selectedPhone = null;
        syncStorageOptionsForVariants([]);
        renderSelectedPreview();
        return;
      }
      variantEl.innerHTML = filtered.map(function (v) {
        var ramTxt = v.ram_gb ? (v.ram_gb + ' GB RAM') : 'RAM specification unavailable';
        var rCnt = v.sample_count || v.dataset_sample_count;
        return '<option value="' + v.id + '">' + v.storage_gb + ' GB / ' + ramTxt + (rCnt ? (' (' + rCnt + ' rows)') : '') + '</option>';
      }).join('');
      state.selectedPhone = filtered[0] || null;
      syncStorageOptionsForVariants(filtered);
      if (state.selectedPhone) {
        var reqId = ++state.specReqSeq;
        var targetId = state.selectedPhone.id;
        renderSelectedPreview();
        api.get('/api/phones/' + targetId + '/specifications').then(function (spec) {
          if (reqId !== state.specReqSeq) return;
          state.selectedPhone = Object.assign({}, state.selectedPhone, spec);
          renderSelectedPreview();
          global.recalc(true);
        }).catch(function () {
          if (reqId !== state.specReqSeq) return;
          renderSelectedPreview();
          global.recalc(true);
        });
      } else {
        renderSelectedPreview();
        global.recalc();
      }
    }

    async function populateVariantSelect(modelName) {
      var regEl = $('regionalVariantSelect');
      var variantEl = $('variantSelect');
      if (regEl) regEl.innerHTML = '<option value="">Loading regions…</option>';
      if (variantEl) variantEl.innerHTML = '<option value="">Loading variants…</option>';
      state.selectedPhone = null;
      renderChipsetPanel(null);
      var firstMatch = state.catalogPhones.find(function (p) { return p.model === modelName; });
      if (!firstMatch) return;
      try {
        var res = await api.get('/api/phones/' + firstMatch.id + '/variants');
        state.modelVariants = res.variants || [];
        var regions = res.regional_variants || ['Global / India'];
        if (regEl) {
          regEl.innerHTML = regions.map(function (r) { return '<option value="' + esc(r) + '">' + esc(r) + '</option>'; }).join('');
          state.selectedRegional = regions[0];
        }
        populateStorageRamSelect(state.selectedRegional);
      } catch (err) {
        state.modelVariants = state.catalogPhones.filter(function (p) { return p.model === modelName; });
        if (regEl) regEl.innerHTML = '<option value="Global / India">Global / India</option>';
        populateStorageRamSelect('');
      }
    }

    async function loadBrandPhones(brand, query) {
      // Strictly clear previous model, regional variant, storage/RAM & chipset whenever brand changes
      setHTML('modelSelect', '<option value="">Loading models…</option>');
      setHTML('regionalVariantSelect', '<option value="">—</option>');
      setHTML('variantSelect', '<option value="">—</option>');
      if (!state.customMode) setHTML('simStorageInput', '<option value="">—</option>');
      state.selectedPhone = null;
      state.modelVariants = [];
      renderChipsetPanel(null);
      try {
        var res = await api.get('/api/phones/search', { brand: brand || undefined, q: query || undefined, page: 1, page_size: 250 });
        state.catalogPhones = res.phones || [];
        var modelEl = $('modelSelect');
        if (!modelEl) return;
        var seen = {}, uniqueModels = [];
        state.catalogPhones.forEach(function (p) { if (!seen[p.model]) { seen[p.model] = true; uniqueModels.push(p); } });
        if (!uniqueModels.length) {
          modelEl.innerHTML = '<option value="">No matching catalogue devices</option>';
          setHTML('regionalVariantSelect', '<option value="">—</option>');
          setHTML('variantSelect', '<option value="">Switch to Custom Phone Mode</option>');
          state.selectedPhone = null;
          showStatus('empty', 'No catalogue phones match "' + (query || brand) + '". Try another search or use Custom Phone Mode.');
          return;
        }
        modelEl.innerHTML = uniqueModels.map(function (p) {
          return '<option value="' + esc(p.model) + '">' + esc(p.brand + ' ' + p.model) + (p.launch_year ? ' (' + p.launch_year + ')' : '') + '</option>';
        }).join('');
        await populateVariantSelect(uniqueModels[0].model);
      } catch (err) { showError(err); }
    }

    async function loadBrands() {
      showStatus('loading', 'Loading smartphone catalogue from the database…');
      try {
        var res = await api.get('/api/phones/brands');
        var container = $('brandChipsContainer');
        var totalVariants = res.brands.reduce(function (acc, b) { return acc + b.variant_count; }, 0);
        setText('catalogCountBadge', res.brand_count + ' Brands · ' + totalVariants + ' DB Variants');
        if (!container) return;
        container.innerHTML = '';
        var on = 'brand-chip px-3 py-1 rounded-full text-xs font-mono bg-deep-ink text-warm-white transition';
        var off = 'brand-chip px-3 py-1 rounded-full text-xs font-mono bg-surface-card border border-border text-deep-ink hover:bg-surface-muted transition';
        res.brands.forEach(function (b, idx) {
          var btn = document.createElement('button');
          btn.type = 'button';
          btn.className = idx === 0 ? on : off;
          btn.textContent = b.brand + ' (' + b.model_count + ')';
          btn.onclick = function () {
            state.selectedBrand = b.brand;
            container.querySelectorAll('.brand-chip').forEach(function (c) { c.className = off; });
            btn.className = on;
            loadBrandPhones(b.brand, val('phoneSearchInput', ''));
          };
          container.appendChild(btn);
        });
        if (res.brands.length) { state.selectedBrand = res.brands[0].brand; await loadBrandPhones(state.selectedBrand, ''); }
      } catch (err) { showError(err, loadBrands); }
    }

    function updateSideCurve(dep, currentAge, currentPrice) {
      var olsPath = $('simOlsLine'), gdPath = $('simGdLine'), dot = $('simCurrentDot');
      if (!olsPath || !gdPath || !dot || !dep) return;
      var all = dep.ols_curve.concat(dep.gd_curve).map(function (p) { return p.estimated_price_inr; }).concat([currentPrice]);
      var pMax = Math.max.apply(null, all.filter(Number.isFinite)) * 1.08 || 1;
      function xOf(a) { return 40 + (Math.max(0, Math.min(5, a)) / 5) * 255; }
      function yOf(p) { return 145 - (Math.max(0, Math.min(pMax, p)) / pMax) * 115; }
      function path(curve) { return curve.map(function (p, i) { return (i ? 'L' : 'M') + xOf(p.age_years).toFixed(1) + ' ' + yOf(p.estimated_price_inr).toFixed(1); }).join(' '); }
      olsPath.setAttribute('d', path(dep.ols_curve));
      gdPath.setAttribute('d', path(dep.gd_curve));
      dot.setAttribute('cx', xOf(currentAge).toFixed(1));
      dot.setAttribute('cy', yOf(currentPrice).toFixed(1));
    }

    global.renderCustomPreviewOnly = function () {
      renderSelectedPreview();
      if (state.customMode) global.recalc();
    };
    global.handlePhoneSearch = function () {
      var q = val('phoneSearchInput', '');
      debounce('phone_search', function () { loadBrandPhones(q.trim() ? '' : state.selectedBrand, q.trim()); }, 220);
    };
    global.handleModelChange = function () { var m = val('modelSelect', ''); if (m) populateVariantSelect(m); };
    global.handleRegionalVariantChange = function () {
      var reg = val('regionalVariantSelect', '');
      state.selectedRegional = reg;
      populateStorageRamSelect(reg);
    };
    global.handleSimStorageChange = function () {
      if (state.customMode) {
        global.recalc();
        return;
      }
      var chosenStorage = parseInt(val('simStorageInput', '0'), 10);
      if (!chosenStorage) return;
      var match = state.modelVariants.find(function (v) {
        return (!state.selectedRegional || v.regional_variant === state.selectedRegional) && v.storage_gb === chosenStorage;
      }) || state.modelVariants.find(function (v) { return v.storage_gb === chosenStorage; });
      if (match) {
        var variantEl = $('variantSelect');
        if (variantEl) variantEl.value = String(match.id);
        global.handleVariantChange();
      } else {
        global.recalc();
      }
    };
    global.handleVariantChange = async function () {
      var id = parseInt(val('variantSelect', '0'), 10);
      if (!id) return;
      var reqId = ++state.specReqSeq;
      try {
        var base = state.modelVariants.find(function (v) { return v.id === id; }) || {};
        var spec = await api.get('/api/phones/' + id + '/specifications');
        if (reqId !== state.specReqSeq) return;
        state.selectedPhone = Object.assign({}, base, spec);
        renderSelectedPreview();
        global.recalc(true);
      } catch (err) {
        if (reqId === state.specReqSeq) showError(err);
      }
    };
    global.toggleCustomPhoneMode = function () {
      state.customMode = !state.customMode;
      var cat = $('catalogSelectorPanel'), cust = $('customPhonePanel'), btn = $('toggleCustomPhoneBtn');
      if (cat) cat.classList.toggle('hidden', state.customMode);
      if (cust) cust.classList.toggle('hidden', !state.customMode);
      if (btn) btn.textContent = state.customMode ? '← Use Database Catalogue' : '+ Custom Phone Mode';
      if (state.customMode) {
        syncStorageOptionsForVariants([]);
      } else {
        populateStorageRamSelect(state.selectedRegional);
      }
      renderSelectedPreview();
      global.recalc();
    };

    global.recalc = function (immediate) {
      var age = parseFloat(val('simAge', '2.0'));
      var storage = parseInt(val('simStorageInput', '128'), 10);
      var battery = parseInt(val('simBattery', '85'), 10);
      var condition = val('simCondition', 'Good');
      setText('simAgeLabel', age.toFixed(2).replace(/0$/, '') + ' yrs');
      setText('simBatteryLabel', battery + '%');
      setText('phoneStorage', storage + ' GB');

      var run = async function () {
        var seq = ++state.recalcSeq;
        try {
          var p = state.selectedPhone;
          var activeBrand = state.customMode ? (val('customBrand', '').trim() || null) : (p ? p.brand : null);
          var activeModel = state.customMode ? (val('customModel', '').trim() || null) : (p ? p.model : null);
          var activeCatalogId = (!state.customMode && p && p.id) ? p.id : null;

          var basic = await api.post('/api/predict/basic', {
            age_years: age,
            storage_gb: storage,
            phone_catalog_id: activeCatalogId,
            brand: activeBrand,
            model: activeModel,
          });
          if (seq !== state.recalcSeq) return;
          state.lastBasic = basic;
          var ols = basic.ols, gd = basic.gradient_descent, agr = basic.comparison.agreement, vr = basic.validation_error_range;
          var cohort = basic.cohort || { scope: 'global_dataset', label: 'All 3,000 database records' };
          setText('baselineCohortTitle', cohort.scope === 'model_cohort'
            ? ('Database-Fitted OLS & GD · ' + cohort.label)
            : (cohort.scope === 'brand_cohort'
              ? ('Brand-Fitted OLS & GD · ' + cohort.label)
              : ('Global 2-Feature Baseline · ' + cohort.label)));
          setText('baselineCohortNote', cohort.scope === 'global_dataset'
            ? 'Fitted on all 3,000 SQLite records (no matching brand/model cohort).'
            : 'Both solvers minimize the exact same linear equation on this phone’s SQLite records, so OLS & GD converge to each other.');
          setText('olsPriceOut', ols.formatted_inr);
          setText('olsEqOut', ols.equation);
          setText('b0Val', signedINR(ols.explainability.intercept_b0_inr));
          setText('ageImpact', signedINR(ols.explainability.age_contribution_inr));
          setText('storageImpact', signedINR(ols.explainability.storage_contribution_inr));
          setText('gdPriceOut', gd.formatted_inr);
          setText('gdEqOut', gd.equation);
          setText('modelDiffAbs', fmtINR(agr.absolute_difference_inr, true));
          setText('modelDiffPct', agr.percentage_difference.toFixed(4) + '%');
          setText('meanPriceOut', basic.comparison.arithmetic_mean_formatted);
          setText('rangeText', vr.lower_formatted + ' – ' + vr.upper_formatted + ' (' + vr.label + ')');
          setText('sideAgreementBadge', agr.high_disagreement ? 'Disagreement ⚠' : 'Converged ✓');

          var dep = await api.post('/api/depreciation', {
            age_years: 0,
            storage_gb: storage,
            additional_years: 5,
            phone_catalog_id: activeCatalogId,
            brand: activeBrand,
            model: activeModel,
          });
          if (seq !== state.recalcSeq) return;
          updateSideCurve(dep, age, ols.predicted_price_inr);

          var customProc = val('customChipset', '').trim() || null;
          var parsedCustomRam = parseFloat(val('customRam', ''));
          var advPayload = {
            brand: activeBrand,
            model: activeModel,
            launch_price_inr: !state.customMode && p ? p.launch_price_inr : null,
            launch_year: !state.customMode && p ? p.launch_year : null,
            ram_gb: state.customMode ? (Number.isFinite(parsedCustomRam) && parsedCustomRam > 0 ? parsedCustomRam : null) : (p ? p.ram_gb : null),
            processor: state.customMode ? customProc : (p ? (p.chipset_name || p.processor) : null),
            display_hz: !state.customMode && p ? p.display_hz : null,
            camera_mp: !state.customMode && p ? p.camera_mp : null,
            age_years: age, storage_gb: storage, battery_health_pct: battery, condition: condition,
          };
          var adv = await api.post('/api/predict/advanced', advPayload);
          if (seq !== state.recalcSeq) return;
          state.lastAdvanced = adv;

          var deviceTitle = state.customMode
            ? (((advPayload.brand || 'Custom Brand') + ' ' + (advPayload.model || 'Phone')).trim() + ' · ' + storage + ' GB (Custom)')
            : (p ? (p.brand + ' ' + p.model + ' · ' + storage + ' GB' + (p.ram_gb ? (' / ' + p.ram_gb + ' GB RAM') : '')) : ('Selected Device · ' + storage + ' GB'));
          setText('advDeviceTitleOut', deviceTitle);
          setText('advRefPriceOut', adv.formatted_inr);
          if (adv.validation_error_range) {
            setText('advRangeOut', '80% held-out error band: ' + adv.validation_error_range.lower_formatted + ' – ' + adv.validation_error_range.upper_formatted);
          }
          var deltaVsBase = adv.predicted_price_inr - ols.predicted_price_inr;
          setText('advVsBaselineOut', signedINR(deltaVsBase) + ' vs DB cohort OLS (' + ols.formatted_inr + ')');

          var specParts = [];
          if (advPayload.launch_price_inr) specParts.push('Launch ' + fmtINR(advPayload.launch_price_inr));
          if (advPayload.processor) specParts.push(advPayload.processor);
          if (advPayload.ram_gb) specParts.push(advPayload.ram_gb + ' GB RAM');
          if (advPayload.display_hz) specParts.push(advPayload.display_hz + ' Hz');
          if (advPayload.camera_mp) specParts.push(advPayload.camera_mp + ' MP');
          specParts.push(condition);
          specParts.push(battery + '% battery');
          setText('advSpecsSentOut', 'Active RF inputs: ' + specParts.join(' · '));

          setText('advDataSupportOut', state.customMode
            ? ('Custom device · ' + adv.defaulted_optional_fields.length + ' training defaults used')
            : ('Catalogue support: ' + ((p && (p.sample_count || p.dataset_sample_count)) ? ((p.sample_count || p.dataset_sample_count) + ' rows · ') : '') + (p ? p.completeness_pct + '% spec' : 'verified') + ' · ' + adv.defaulted_optional_fields.length + ' optional defaults'));
          showStatus(basic.warnings.length ? 'empty' : 'ok',
            '22-feat RF: ' + adv.formatted_inr + ' · DB Cohort OLS ' + ols.formatted_inr + ' vs GD ' + gd.formatted_inr +
            ' (Δ ' + fmtINR(agr.absolute_difference_inr, true) + ' · ' + cohort.label + ')' +
            (basic.warnings.length ? ' · ⚠ ' + basic.warnings.join(' ') : ''));
        } catch (err) {
          if (seq === state.recalcSeq) showError(err, function () { global.recalc(true); });
        }
      };
      if (immediate) run(); else debounce('sim_recalc', run, 160);
    };

    global.saveCurrentValuation = async function () {
      if (!state.lastBasic) { showStatus('invalid_input', 'Calculate a valuation before saving to the database.'); return; }
      var p = state.selectedPhone;
      try {
        await api.post('/api/valuation/save', {
          phone_catalog_id: !state.customMode && p ? p.id : null,
          brand: state.customMode ? (val('customBrand', '') || 'Custom') : (p ? p.brand : null),
          model: state.customMode ? (val('customModel', '') || 'Device') : (p ? p.model : null),
          age_years: parseFloat(val('simAge', '2.0')),
          storage_gb: parseInt(val('simStorageInput', '128'), 10),
          ram_gb: !state.customMode && p ? p.ram_gb : parseFloat(val('customRam', '8')),
          condition: val('simCondition', 'Good'),
          battery_health_pct: parseInt(val('simBattery', '85'), 10),
          scipy_ols_prediction: state.lastBasic.ols.predicted_price_inr,
          numpy_gd_prediction: state.lastBasic.gradient_descent.predicted_price_inr,
          comparison_estimate: state.lastBasic.comparison.arithmetic_mean_inr,
          advanced_prediction: state.lastAdvanced ? state.lastAdvanced.predicted_price_inr : null,
          model_version: state.modelVersion,
        });
        showStatus('ok', 'Valuation persisted to database (valuation_history).');
        loadValuationHistory();
      } catch (err) { showError(err); }
    };

    loadSideMetrics();
    loadValuationHistory();
    loadBrands();
  }

  // =========================================================================
  // 3. ADVANCED VALUATION (RandomForest)
  // =========================================================================
  function initAdvancedValuation() {
    var brandSelect = $('advBrand');
    var brands = [];

    function payloadFor(brand) {
      return {
        brand: brand,
        storage_gb: parseInt(val('advStorage', '256'), 10),
        age_years: parseFloat(val('advAge', '1.0')),
        battery_health_pct: parseInt(val('advBat', '94'), 10),
        box: ($('advBox') || { checked: true }).checked ? 'Yes' : 'No',
        network: ($('adv5G') || { checked: true }).checked ? '5G' : '4G',
      };
    }

    global.updateAdv = function () {
      var p = payloadFor(brandSelect ? brandSelect.value : 'Apple');
      setText('advAgeVal', p.age_years.toFixed(1) + ' yrs');
      setText('advBatVal', p.battery_health_pct + '%');
      setText('advSpecBadge', p.storage_gb + ' GB');
      setText('advBatChip', p.battery_health_pct + '%');
      setText('advBatChipText', p.battery_health_pct + '%');
      setText('advBatLine', p.battery_health_pct + '%');
      setText('advBrandLine', p.brand);
      setText('advAccLine', 'Box ' + p.box + ' · ' + p.network);
      setText('advAccChip', 'Box ' + p.box + ' · ' + p.network);
      var arc = $('advBatteryArc');
      if (arc) arc.setAttribute('stroke-dashoffset', String((100.5 * (1 - p.battery_health_pct / 100)).toFixed(1)));
      setText('advPrice', '…');

      debounce('adv_predict', function () {
        guard(async function () {
          var data = await api.post('/api/predict/advanced', p);
          setText('advPrice', data.formatted_inr);
          setText('advBaseLine', fmtINR(data.baseline_ols_reference_inr));
          var vr = data.validation_error_range;
          showStatus('ok', 'RandomForest (22-feature): ' + data.formatted_inr + ' · Validation-error range ' + vr.lower_formatted + '–' + vr.upper_formatted +
            ' · 2-feature OLS reference ' + fmtINR(data.baseline_ols_reference_inr) +
            (data.defaulted_optional_fields.length ? ' · ' + data.defaulted_optional_fields.length + ' unspecified fields use training defaults' : ''));

          var list = brands.length ? brands : [p.brand];
          var preds = await Promise.all(list.map(function (b) {
            return api.post('/api/predict/advanced', payloadFor(b)).then(function (r) { return { brand: b, y: r.predicted_price_inr }; });
          }));
          preds.sort(function (a, b) { return b.y - a.y; });
          chart('advChart', {
            kind: 'bars', title: 'RandomForest estimate by brand',
            subtitle: 'Same configuration (' + p.storage_gb + ' GB · ' + p.age_years + 'y · battery ' + p.battery_health_pct + '%), only brand changes',
            categories: preds.map(function (d) { return d.brand; }),
            y: Object.assign({ label: 'Predicted resale (INR)' }, inrAxis),
            series: [{ name: 'RF prediction', color: C.sapphire, data: cleanBars(preds.map(function (d) {
              return { label: d.brand, y: d.y, color: d.brand === p.brand ? C.ruby : C.cobalt };
            })) }],
          });
        }, global.updateAdv);
      }, 220);
    };

    api.get('/api/phones/brands').then(function (res) {
      brands = (res.brands || []).map(function (b) { return b.brand; });
      if (brandSelect && brands.length) {
        var cur = brandSelect.value;
        brandSelect.innerHTML = res.brands.map(function (b) {
          return '<option value="' + esc(b.brand) + '">' + esc(b.brand) + ' (' + b.record_count + ' DB records)</option>';
        }).join('');
        if (brands.indexOf(cur) >= 0) brandSelect.value = cur;
      }
      global.updateAdv();
    }).catch(function (err) { showError(err, global.updateAdv); global.updateAdv(); });
  }

  // =========================================================================
  // 4. FAIR DEAL DETECTOR
  // =========================================================================
  function initFairDeal() {
    getFormulas().then(function (f) { setText('dealFormulaText', f.ols.equation); }).catch(function () {});

    global.setAsk = function (amount) {
      var el = $('askPrice');
      if (el) el.value = String(amount);
      global.auditDeal();
    };

    global.auditDeal = function () {
      var ask = parseFloat(val('askPrice', '0') || '0');
      var age = parseFloat(val('dealAge', '1.5'));
      var gb = parseInt(val('dealGb', '256'), 10);
      setText('dealAgeLabel', age.toFixed(1) + ' yrs');
      if (!(ask > 0)) { showStatus('invalid_input', 'Enter an asking price greater than ₹0.'); return; }

      debounce('fair_deal', function () {
        guard(async function () {
          var res = await Promise.all([
            api.post('/api/fair-deal', { asking_price_inr: ask, age_years: age, storage_gb: gb, selected_model: 'ols' }),
            api.post('/api/depreciation', { age_years: 0, storage_gb: gb, additional_years: 5 }),
          ]);
          var data = res[0], dep = res[1], v = data.verdict;
          setText('modelFairVal', v.predicted_price_formatted);
          setText('sellerAskVal', v.asking_price_formatted);
          setText('dealDelta', signedINR(v.difference_inr) + ' (' + (v.percentage_difference >= 0 ? '+' : '') + v.percentage_difference + '%)');
          setText('dealDeltaLabel', v.difference_inr >= 0 ? 'above the OLS estimate' : 'below the OLS estimate');
          setText('dealVerdictText', v.guidance);
          var deltaEl = $('dealDelta');
          if (deltaEl) deltaEl.style.color = v.classification === 'above_estimated_value' ? C.coral : (v.classification === 'below_estimated_value' ? C.mint : C.champagne);

          var marker = $('dealMarker');
          if (marker) marker.style.left = Math.max(4, Math.min(96, 50 + (v.percentage_difference / 40) * 46)) + '%';
          var badge = $('dealBadge');
          if (badge) {
            badge.className = 'nx-status ' + (v.classification === 'below_estimated_value' ? 'nx-status--ok' :
              v.classification === 'close_to_estimated_value' ? 'nx-status--warn' : 'nx-status--error');
            badge.textContent = v.classification_label;
          }

          var predicted = v.predicted_price_inr;
          var tol = fin(v.tolerance_pct) || 7.5;
          chart('dealChart', {
            kind: 'line', title: 'Estimated value across ages vs. fixed asking price',
            subtitle: gb + ' GB · OLS curve from /api/depreciation · shaded = ±' + tol + '% fair band at current age',
            x: { label: 'Device age (years)', format: function (x) { return x + 'y'; } },
            y: Object.assign({ label: 'INR' }, inrAxis), zero: true,
            band: { from: predicted * (1 - tol / 100), to: predicted * (1 + tol / 100), color: C.champagne, opacity: 0.35, label: 'Fair band' },
            annotations: [{ x: age, y: predicted, text: 'Now · ' + v.predicted_price_formatted, color: C.emerald }],
            series: [
              { name: 'OLS estimated value', color: C.emerald, area: true, data: cleanXY(dep.ols_curve.map(function (p) { return { x: p.age_years, y: p.estimated_price_inr }; })) },
              { name: 'Seller asking price', color: C.ruby, dash: '6 5', data: [{ x: 0, y: ask }, { x: 5, y: ask }] },
            ],
          });
          showStatus('ok', 'Live fair-deal audit · ' + data.dataset_disclosure);
        }, global.auditDeal);
      }, 180);
    };
    global.auditDeal();
  }

  // =========================================================================
  // 5. DEPRECIATION SIMULATOR (OLS + GD)
  // =========================================================================
  function initDepreciation() {
    global.renderTimeline = function () {
      var age = parseFloat(val('depAge', '1.0'));
      var gb = parseInt(val('depStorage', '256'), 10);
      var horizon = parseInt(val('depHorizon', '4'), 10);
      setText('depAgeVal', age.toFixed(1) + ' yrs');
      setText('depHorizonVal', '+' + horizon + ' yrs');

      debounce('depreciation', function () {
        guard(async function () {
          var data = await api.post('/api/depreciation', { age_years: age, storage_gb: gb, additional_years: horizon, selected_model: 'ols' });
          var olsC = cleanXY(data.ols_curve.map(function (p) { return { x: p.age_years, y: p.estimated_price_inr }; }));
          var gdC = cleanXY(data.gd_curve.map(function (p) { return { x: p.age_years, y: p.estimated_price_inr }; }));
          var sc = data.scenarios;
          var first = sc[0], last = sc[sc.length - 1];
          var futureAge = age + horizon;
          var maxAge = data.supported_age_range.max;

          setText('depLaunch', fmtINR(data.current_ols_price_inr));
          setText('depSlope', sc.length > 1 ? signedINR(sc[1].ols_inr_change) + '/yr' : '—');
          var retention = first.ols_price_inr > 0 ? (last.ols_price_inr / first.ols_price_inr) * 100 : null;
          setText('depResidual', retention === null ? '—' : pct(retention));
          setText('depResidualNote', 'OLS ' + last.ols_formatted_inr + ' · GD ' + last.gd_formatted_inr + ' at ' + futureAge.toFixed(1) + 'y');
          setText('depRangeBadge', 'Training age domain: ' + data.supported_age_range.min.toFixed(1) + ' – ' + maxAge.toFixed(1) + ' yrs');
          setText('depOlsEq', data.ols_equation);
          setText('depGdEq', data.gd_equation);

          var warns = (data.warnings || []).slice();
          if (sc.some(function (s) { return s.ols_price_inr <= 0; })) {
            warns.push('The linear model predicts a non-positive value at some projected ages — this is an artefact of extrapolating a straight line, not a real price.');
          }
          var wb = $('depWarnBanner');
          if (wb) wb.classList.toggle('hidden', !warns.length);
          setText('depWarnText', warns.join(' ') + (warns.length && data.scientific_limitation ? ' ' + data.scientific_limitation : ''));

          var ann = [{ x: age, y: first.ols_price_inr, text: 'Current ' + age + 'y', color: C.ocean }];
          ann.push({ x: futureAge, y: last.ols_price_inr, text: (futureAge > maxAge ? '⚠ ' : '') + 'Future ' + futureAge + 'y', color: futureAge > maxAge ? C.ruby : C.coral });
          chart('depChart', {
            kind: 'line', title: 'Projected resale value', subtitle: gb + ' GB · ' + age + 'y → ' + futureAge + 'y',
            x: { label: 'Device age (years)', format: function (x) { return x + 'y'; } },
            y: Object.assign({ label: 'Predicted resale (INR)' }, inrAxis), zero: true,
            annotations: ann,
            series: [
              { name: 'SciPy OLS', color: C.coral, area: true, dots: true, data: olsC },
              { name: 'NumPy GD', color: C.cobalt, dash: '6 5', dots: true, data: gdC },
            ],
          });

          setHTML('yearMarkers', sc.map(function (s) {
            return '<div class="nx-glass-dark rounded-md p-3.5 space-y-1 ' + (s.extrapolated ? 'border border-coral/50' : '') + '">' +
              '<span class="font-mono text-xs text-champagne">Age ' + s.age_years + 'y · ' + esc(s.label) + '</span>' +
              '<p class="font-display font-bold text-lg text-warm-white tabular-nums">' + esc(s.ols_formatted_inr) + '</p>' +
              '<span class="text-[11px] text-mint block font-mono">GD ' + esc(s.gd_formatted_inr) + '</span>' +
              '<span class="text-[11px] text-on-ink-muted block">' +
              (s.year_offset === 0 ? 'Current estimate' : signedINR(s.ols_inr_change) + ' (' + s.ols_percentage_change + '%)') +
              (s.extrapolated ? ' · ⚠ Extrapolated' : '') + '</span></div>';
          }).join(''));

          showStatus(warns.length ? 'empty' : 'ok', 'Saved-model depreciation (OLS & GD) · supported age range [' +
            data.supported_age_range.min + ', ' + maxAge + '] yrs' + (warns.length ? ' · ⚠ ' + warns[0] : ''));
        }, global.renderTimeline);
      }, 150);
    };
    global.renderTimeline();
  }

  // =========================================================================
  // 6. MODEL LABORATORY
  // =========================================================================
  function initModelLaboratory() {
    var lab = { metrics: null, formulas: null, diag: null, expHistory: null };

    function convSpec() {
      var lh = lab.diag.loss_history;
      var series = [
        { name: 'Production GD (deploy, α=' + lh.deploy_run.learning_rate + ')', color: C.turquoise, area: true,
          data: cleanXY(lh.deploy_run.history.map(function (h) { return { x: h.iteration, y: h.loss }; })) },
        { name: 'Evaluation GD (80% train)', color: C.aqua, dash: '5 5',
          data: cleanXY(lh.eval_run.history.map(function (h) { return { x: h.iteration, y: h.loss }; })) },
      ];
      if (lab.expHistory) series.push(lab.expHistory);
      return {
        kind: 'line', title: 'Gradient Descent cost J(θ) per iteration',
        subtitle: 'Half-MSE on standardised target · actual saved training history',
        x: { label: 'Iteration' },
        y: { label: 'J(θ)', format: function (v) { return v.toFixed(3); }, tooltip: function (v) { return v.toFixed(6); } },
        series: series,
      };
    }

    function render() {
      var m = lab.metrics, f = lab.formulas, d = lab.diag;
      var olsT = m.baseline.ols.held_out_test, gdT = m.baseline.gradient_descent.held_out_test;
      var oc = f.ols.raw_coefficients, gc = f.gradient_descent.raw_coefficients;
      var cmp = d.model_comparison_held_out;
      var gdS = f.gradient_descent;

      setText('labOlsEq', f.ols.equation); setText('labGdEq', gdS.equation);
      setText('labOlsB0', fmtINR(oc.b0_intercept, true)); setText('labGdB0', fmtINR(gc.b0_intercept, true));
      setText('labOlsB1', signedINR(oc.b1_age_years) + '/yr'); setText('labGdB1', signedINR(gc.b1_age_years) + '/yr');
      setText('labOlsB2', oc.b2_storage_gb.toFixed(4) + '/GB'); setText('labGdB2', gc.b2_storage_gb.toFixed(4) + '/GB');
      setText('labOlsCond', f.ols.numerical_rank + ' / ' + f.ols.condition_number.toFixed(4));
      setText('labOlsTime', f.ols.training_time_ms.toFixed(3) + ' ms');
      setText('labGdTime', gdS.training_time_ms.toFixed(3) + ' ms');
      setText('labGdStatus', (gdS.converged ? 'Converged' : 'Not converged') + ' · ' + gdS.iterations_completed + ' iters');
      setText('heroAlpha', String(gdS.learning_rate));
      setText('labInitLoss', gdS.initial_loss.toFixed(4));
      setText('labFinalLoss', gdS.final_loss.toFixed(6));
      setText('convEpochs', gdS.stop_reason.replace(/_/g, ' '));
      setText('labSideEpoch', gdS.iterations_completed + ' iters · α ' + gdS.learning_rate);
      setText('labVersionTag', m.model_version + ' · seed ' + m.baseline.split_info.random_seed);
      setText('labParityBadge', 'Mean |Δ| ₹' + cmp.mean_abs_prediction_diff_inr.toFixed(4));
      var adv = m.advanced && m.advanced.held_out_test;
      setText('labAdvSummary', adv ? 'MAE ' + fmtINR(adv.mae) + ', R² ' + adv.r2.toFixed(4) : 'not trained');

      function row(label, a, b, diff, cls) {
        return '<tr><td class="py-2 text-on-ink-muted">' + label + '</td><td class="py-2 text-right font-mono tabular-nums ' + (cls || '') + '">' + a +
          '</td><td class="py-2 text-right font-mono tabular-nums">' + b + '</td><td class="py-2 text-right font-mono tabular-nums text-champagne">' + diff + '</td></tr>';
      }
      setHTML('labMetricsBody', [
        row('Intercept b₀', fmtINR(oc.b0_intercept, true), fmtINR(gc.b0_intercept, true), '₹' + cmp.intercept_diff_inr.toFixed(4)),
        row('Age coeff b₁', oc.b1_age_years.toFixed(2), gc.b1_age_years.toFixed(2), '₹' + cmp.age_coeff_diff_inr.toFixed(4)),
        row('Storage coeff b₂', oc.b2_storage_gb.toFixed(4), gc.b2_storage_gb.toFixed(4), '₹' + cmp.storage_coeff_diff_inr.toFixed(6)),
        row('MAE', fmtINR(olsT.mae, true), fmtINR(gdT.mae, true), '₹' + Math.abs(olsT.mae - gdT.mae).toFixed(4)),
        row('MSE', Math.round(olsT.mse).toLocaleString('en-IN'), Math.round(gdT.mse).toLocaleString('en-IN'), Math.abs(olsT.mse - gdT.mse).toFixed(2)),
        row('RMSE', fmtINR(olsT.rmse, true), fmtINR(gdT.rmse, true), '₹' + Math.abs(olsT.rmse - gdT.rmse).toFixed(4)),
        row('R² (goodness of fit)', olsT.r2.toFixed(6), gdT.r2.toFixed(6), Math.abs(olsT.r2 - gdT.r2).toFixed(6), 'text-tangerine'),
        row('Eval training time', m.baseline.ols.training_time_ms.toFixed(3) + ' ms', m.baseline.gradient_descent.training_time_ms.toFixed(3) + ' ms', '—'),
        row('Mean |pred diff|', '—', '—', '₹' + cmp.mean_abs_prediction_diff_inr.toFixed(4)),
        row('Max |pred diff|', '—', '—', '₹' + cmp.max_abs_prediction_diff_inr.toFixed(4)),
        row('Convergence', 'closed form', gdS.converged ? 'converged (' + gdS.iterations_completed + ')' : 'not converged', '—'),
      ].join(''));

      chart('convChart', convSpec());

      chart('coeffChart', {
        kind: 'bars', title: 'Learned coefficients: OLS vs GD', subtitle: '|b₂| scaled ×1000 to share the axis',
        categories: ['OLS b₀', 'GD b₀', 'OLS |b₁|', 'GD |b₁|', 'OLS |b₂|×1000', 'GD |b₂|×1000'],
        y: Object.assign({ label: 'INR magnitude' }, inrAxis),
        series: [{ name: 'Coefficient magnitude', color: C.coral, data: cleanBars([
          { label: 'OLS b₀', y: Math.abs(oc.b0_intercept), color: C.ruby },
          { label: 'GD b₀', y: Math.abs(gc.b0_intercept), color: C.turquoise },
          { label: 'OLS |b₁|', y: Math.abs(oc.b1_age_years), color: C.coral },
          { label: 'GD |b₁|', y: Math.abs(gc.b1_age_years), color: C.teal },
          { label: 'OLS |b₂|×1000', y: Math.abs(oc.b2_storage_gb) * 1000, color: C.champagne },
          { label: 'GD |b₂|×1000', y: Math.abs(gc.b2_storage_gb) * 1000, color: C.aqua },
        ]) }],
      });

      var par = d.parity_samples || [];
      var lo = Math.min.apply(null, par.map(function (p) { return p.ols_pred_inr; }));
      var hi = Math.max.apply(null, par.map(function (p) { return p.ols_pred_inr; }));
      chart('parityChart', {
        kind: 'line', title: 'OLS vs GD predictions on held-out rows', subtitle: par.length + ' sampled test rows · dashed = perfect parity',
        x: Object.assign({ label: 'SciPy OLS prediction (INR)' }, inrAxis),
        y: Object.assign({ label: 'NumPy GD prediction (INR)' }, inrAxis),
        series: [
          { name: 'y = x', color: C.champagne, dash: '4 4', width: 1.4, data: cleanXY([{ x: lo, y: lo }, { x: hi, y: hi }]) },
          { name: 'Test rows', color: C.turquoise, kind: 'points', dotR: 4, data: cleanXY(par.map(function (p) { return { x: p.ols_pred_inr, y: p.gd_pred_inr }; })) },
        ],
      });

      var rq = d.residual_quantiles;
      chart('labResidualChart', {
        kind: 'bars', title: 'Held-out residual statistics', subtitle: 'Residual = actual − predicted (INR)', zero: true,
        categories: ['OLS P10', 'GD P10', 'OLS P50', 'GD P50', 'OLS P90', 'GD P90', 'OLS MAE', 'GD MAE', 'OLS RMSE', 'GD RMSE'],
        y: Object.assign({ label: 'INR' }, inrAxis),
        series: [{ name: 'Residual statistic', color: C.coral, data: cleanBars([
          { label: 'OLS P10', y: rq.ols.q_low_inr, color: C.coral }, { label: 'GD P10', y: rq.gradient_descent.q_low_inr, color: C.turquoise },
          { label: 'OLS P50', y: rq.ols.q_median_inr, color: C.coral }, { label: 'GD P50', y: rq.gradient_descent.q_median_inr, color: C.turquoise },
          { label: 'OLS P90', y: rq.ols.q_high_inr, color: C.coral }, { label: 'GD P90', y: rq.gradient_descent.q_high_inr, color: C.turquoise },
          { label: 'OLS MAE', y: olsT.mae, color: C.ruby }, { label: 'GD MAE', y: gdT.mae, color: C.teal },
          { label: 'OLS RMSE', y: olsT.rmse, color: C.ruby }, { label: 'GD RMSE', y: gdT.rmse, color: C.teal },
        ]) }],
      });
    }

    async function loadLab() {
      showStatus('loading', 'Loading live SciPy OLS, NumPy GD & RandomForest diagnostics…');
      var res = await Promise.all([getMetrics(), getFormulas(), getDiagnostics()]);
      lab.metrics = res[0]; lab.formulas = res[1]; lab.diag = res[2];
      require(lab.diag, 'loss_history.deploy_run.history');
      render();
      showStatus('ok', 'Live artifacts loaded (' + lab.metrics.model_version + ') · max held-out OLS/GD prediction difference ₹' +
        lab.diag.model_comparison_held_out.max_abs_prediction_diff_inr.toFixed(4));
    }

    global.updateExp = function () {
      var lr = parseFloat(val('lrInput', '0.05'));
      var ep = parseInt(val('epInput', '300'), 10);
      setText('lrVal', lr.toFixed(3));
      setText('epVal', String(ep));
      debounce('lab_exp', function () {
        guard(async function () {
          var data = await api.post('/api/math/experiment', { learning_rate: lr, iterations: ep, age_years: 2.0, storage_gb: 128.0 });
          lab.expHistory = data.diverged ? null : {
            name: 'Your experiment (α=' + lr.toFixed(3) + ')', color: C.coral, width: 2,
            data: cleanXY(data.loss_history.map(function (h) { return { x: h.iteration, y: h.loss }; })),
          };
          setText('expSummary', data.diverged
            ? '⚠ Diverged at α=' + lr.toFixed(3) + ' — ' + (data.warnings[0] || '')
            : 'α=' + lr.toFixed(3) + ' · ' + data.iterations_completed + ' iters · ' + (data.converged ? 'converged' : 'not converged') +
              ' · J=' + data.final_loss.toFixed(6) + ' · pred(2y,128GB) ' + data.experiment_prediction_formatted + ' vs OLS ' + data.ols_reference_formatted);
          if (lab.diag) chart('convChart', convSpec());
        }, global.updateExp);
      }, 260);
    };

    global.animateConvergence = function () { if (lab.diag) remount('convChart', convSpec()); else guard(loadLab, function () { guard(loadLab); }); };
    guard(loadLab, function () { guard(loadLab); });
  }

  // =========================================================================
  // 7. EXPLAINABLE AI
  // =========================================================================
  function initExplainableAI() {
    var rfRendered = false;

    function renderRf(afi) {
      if (rfRendered || !afi) return;
      var top = (afi.gini_feature_importance || []).slice(0, 10);
      var perm = {};
      (afi.permutation_importance || []).forEach(function (p) { perm[p.feature] = p.mae_increase_inr; });
      chart('xaiRfChart', {
        kind: 'bars', title: 'RandomForest Gini importance (top 10 of 22)', subtitle: 'Share of impurity reduction · hover for permutation ΔMAE',
        categories: top.map(function (t) { return t.feature; }),
        y: { label: 'Importance (%)', format: function (v) { return v.toFixed(0) + '%'; }, tooltip: function (v) { return v.toFixed(2) + '%'; } },
        series: [{ name: 'Gini importance', color: C.sapphire, data: cleanBars(top.map(function (t, i) {
          return { label: t.feature + (perm[t.feature] !== undefined ? ' (perm ΔMAE ' + fmtINR(perm[t.feature]) + ')' : ''), y: t.importance * 100, color: i === 0 ? C.ruby : (i < 3 ? C.turquoise : C.sapphire) };
        })) }],
      });
      if (afi.disclosure) setHTML('xaiRfNote', '<strong>Important statistical disclosure:</strong> ' + esc(afi.disclosure) +
        ' Gini importance can also favour high-cardinality features; permutation ΔMAE is measured on held-out data.');
      rfRendered = true;
    }

    function narrative(name, e, b1, b2, age, gb) {
      return name + ' starts from the intercept ' + fmtINR(e.intercept_b0_inr) + ', adds ' + signedINR(e.age_contribution_inr) +
        ' for age (' + age + ' yrs × ' + b1.toFixed(2) + ') and ' + signedINR(e.storage_contribution_inr) + ' for storage (' + gb + ' GB × ' + b2.toFixed(4) +
        '), giving ' + fmtINR(e.final_prediction_inr, true) + '. Reconstruction error: ₹' + e.reconstruction_error_inr.toFixed(4) + '.';
    }

    async function run() {
      var age = parseFloat(val('xaiAgeInput', '1.5'));
      var gb = parseInt(val('xaiStorageInput', '256'), 10);
      var which = val('xaiModelSelect', 'ols');
      setText('xaiAgeOut', age.toFixed(1));
      var data = await api.post('/api/predict/basic', { age_years: age, storage_gb: gb });
      var blk = which === 'gradient_descent' ? data.gradient_descent : data.ols;
      var e = require(blk, 'explainability');
      var co = blk.raw_coefficients;
      var label = which === 'gradient_descent' ? 'NumPy Gradient Descent' : 'SciPy OLS';
      var vr = data.validation_error_range;

      setText('xaiModelBadge', label + ' · Active model');
      setText('xaiTotal', blk.formatted_inr);
      setText('xaiConfidence', 'Validation-error range: ' + vr.lower_formatted + ' – ' + vr.upper_formatted + ' (80% held-out residual quantiles)');
      setText('xaiEq', blk.equation);
      setText('xaiSubstEq', co.b0_intercept.toFixed(2) + ' + (' + co.b1_age_years.toFixed(2) + ' × ' + age + ') + (' + co.b2_storage_gb.toFixed(4) + ' × ' + gb + ') = ' + e.final_prediction_inr.toFixed(2));
      setText('xaiBaseVal', signedINR(e.intercept_b0_inr));
      setText('xaiAgeVal', signedINR(e.age_contribution_inr));
      setText('xaiStorVal', signedINR(e.storage_contribution_inr));
      setText('xaiSumCheck', 'Reconstruction error: ₹' + e.reconstruction_error_inr.toFixed(4));
      var check = $('xaiCheck');
      if (check) {
        var ok = Math.abs(e.reconstruction_error_inr) < 0.01;
        check.className = 'nx-status ' + (ok ? 'nx-status--ok' : 'nx-status--warn');
        check.textContent = ok ? 'balanced' : 'residual ₹' + e.reconstruction_error_inr.toFixed(2);
      }
      var ref = Math.max(Math.abs(e.intercept_b0_inr), 1);
      var ab = $('xaiAgeBar'), sb = $('xaiStorBar');
      if (ab) ab.style.width = Math.min(100, Math.max(2, Math.abs(e.age_contribution_inr) / ref * 100)) + '%';
      if (sb) sb.style.width = Math.min(100, Math.max(1, Math.abs(e.storage_contribution_inr) / ref * 100)) + '%';
      var fp = e.final_prediction_inr;
      if (Math.abs(fp) > 1e-9) {
        setText('xaiShareBase', pct(e.intercept_b0_inr / fp * 100));
        setText('xaiShareAge', pct(e.age_contribution_inr / fp * 100));
        setText('xaiShareStor', pct(e.storage_contribution_inr / fp * 100, 2));
      }

      chart('waterfallChart', {
        kind: 'waterfall', title: label + ' exact additive decomposition', subtitle: age + ' yrs · ' + gb + ' GB · b₀ + C_age + C_storage = P̂',
        categories: ['Intercept b₀', 'Age C_age', 'Storage C_storage', 'Predicted P̂'],
        y: Object.assign({ label: 'INR' }, inrAxis),
        series: [{ name: 'Contribution', color: C.champagne, data: [
          { label: 'Intercept b₀', value: e.intercept_b0_inr, color: C.champagne },
          { label: 'Age C_age', value: e.age_contribution_inr, color: e.age_contribution_inr < 0 ? C.ruby : C.turquoise },
          { label: 'Storage C_storage', value: e.storage_contribution_inr, color: e.storage_contribution_inr < 0 ? C.coral : C.turquoise },
          { label: 'Predicted P̂', value: fp, total: true, color: C.gold },
        ].filter(function (d) { return fin(d.value) !== null; }) }],
      });

      var oe = data.ols.explainability, ge = data.gradient_descent.explainability;
      var oco = data.ols.raw_coefficients, gco = data.gradient_descent.raw_coefficients;
      setText('xaiOlsNarrative', narrative('SciPy OLS', oe, oco.b1_age_years, oco.b2_storage_gb, age, gb));
      setText('xaiGdNarrative', narrative('NumPy Gradient Descent', ge, gco.b1_age_years, gco.b2_storage_gb, age, gb));
      function cmpRow(lbl, a, b) {
        return '<tr><td>' + lbl + '</td><td class="text-right font-mono tabular-nums">' + fmtINR(a, true) + '</td><td class="text-right font-mono tabular-nums">' +
          fmtINR(b, true) + '</td><td class="text-right font-mono tabular-nums text-emerald">₹' + Math.abs(a - b).toFixed(4) + '</td></tr>';
      }
      setHTML('xaiCompareBody', [
        cmpRow('Intercept b₀', oe.intercept_b0_inr, ge.intercept_b0_inr),
        cmpRow('C_age = b₁ × Age', oe.age_contribution_inr, ge.age_contribution_inr),
        cmpRow('C_storage = b₂ × Storage', oe.storage_contribution_inr, ge.storage_contribution_inr),
        cmpRow('<strong>Total predicted price</strong>', oe.final_prediction_inr, ge.final_prediction_inr),
      ].join(''));
      setText('xaiSolverDeltaBadge', '|OLS − GD| = ₹' + Math.abs(oe.final_prediction_inr - ge.final_prediction_inr).toFixed(4));

      renderRf(data.advanced_feature_importance);
      showStatus(data.warnings.length ? 'empty' : 'ok', 'Exact additive decomposition · ' + fmtINR(e.intercept_b0_inr) + ' ' + signedINR(e.age_contribution_inr) +
        ' ' + signedINR(e.storage_contribution_inr) + ' = ' + blk.formatted_inr + (data.warnings.length ? ' · ⚠ ' + data.warnings.join(' ') : ''));
    }

    global.updateXaiControls = function () { debounce('xai', function () { guard(run, global.updateXaiControls); }, 150); };
    global.loadCase = function (age, gb, btn) {
      var a = $('xaiAgeInput'), s = $('xaiStorageInput');
      if (a) a.value = String(age);
      if (s) s.value = String(gb);
      document.querySelectorAll('.case-btn').forEach(function (b) { b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'); });
      global.updateXaiControls();
    };
    global.updateXaiControls();
  }

  // =========================================================================
  // 8. DATASET EXPLORER
  // =========================================================================
  function initDatasetExplorer() {
    var st = { page: 1, totalPages: 1, sortBy: null, sortDir: 'desc', clientSort: null, rows: [] };
    var SORT_MAP = { model: 'model', age: 'age_years', gb: 'storage_gb', grade: 'condition', actual: 'estimated_resale_price_inr' };
    var CLIENT_SORT = { pred: 'ols_predicted_price_inr', error: 'ols_error_inr' };

    function condChip(c) {
      var cls = c === 'Excellent' ? '!border-emerald/30 !bg-mint-surface !text-on-mint-surface' :
        c === 'Good' ? '!border-gold/35 !bg-champagne !text-on-champagne' :
        c === 'Fair' ? '!border-coral/30 !bg-peach-surface !text-on-peach-surface' : '!border-ruby/30 !bg-ruby/10 !text-ruby';
      return '<span class="nx-chip ' + cls + '">' + esc(c || '—') + '</span>';
    }

    function renderRows() {
      var rows = st.rows.slice();
      if (st.clientSort) {
        var k = st.clientSort, dir = st.sortDir === 'asc' ? 1 : -1;
        rows.sort(function (a, b) { return ((a[k] || 0) - (b[k] || 0)) * dir; });
      }
      var tbody = $('dsBody');
      if (!tbody) return;
      if (!rows.length) {
        tbody.innerHTML = '<tr><td colspan="7" class="!py-10 text-center"><p class="font-display font-bold text-[15px] text-deep-ink">No records match those filters</p>' +
          '<p class="text-[12px] text-on-surface-variant mt-1">Clear the search or choose a different condition.</p>' +
          '<button type="button" onclick="resetFilters()" class="nx-btn nx-btn-ghost !py-1.5 !text-[11.5px] mt-3">Reset filters</button></td></tr>';
        return;
      }
      tbody.innerHTML = rows.map(function (r) {
        var err = fin(r.ols_error_inr);
        return '<tr><td class="font-medium text-deep-ink">' + esc((r.brand || '') + ' ' + (r.model || '')) + '<span class="block font-mono text-[10px] text-on-surface-variant">' + esc(r.city || '') + '</span></td>' +
          '<td class="tabular-nums">' + esc(r.age_years) + ' yrs</td><td class="tabular-nums">' + esc(r.storage_gb) + ' GB</td><td>' + condChip(r.condition) + '</td>' +
          '<td class="text-right font-mono tabular-nums">' + fmtINR(r.estimated_resale_price_inr) + '</td>' +
          '<td class="text-right font-mono tabular-nums">' + (r.ols_predicted_price_inr !== undefined ? fmtINR(r.ols_predicted_price_inr) : '—') + '</td>' +
          '<td class="text-right font-mono tabular-nums ' + (err === null ? '' : err >= 0 ? 'text-emerald' : 'text-ruby') + '">' + (err === null ? '—' : signedINR(err)) + '</td></tr>';
      }).join('');
    }

    async function fetchRows() {
      var q = val('dsSearch', ''), cond = val('dsCond', 'all');
      var params = { page: st.page, page_size: 20, search: q || undefined, condition: cond };
      if (st.sortBy) { params.sort_by = st.sortBy; params.sort_dir = st.sortDir; }
      var res = await Promise.all([api.get('/api/dataset/summary'), api.get('/api/dataset/rows', params),
        api.get('/api/dataset/rows', { page: 1, page_size: 200, search: q || undefined, condition: cond })]);
      var summary = res[0], pageData = res[1], sample = res[2];
      st.rows = pageData.rows || [];
      st.totalPages = Math.max(1, pageData.total_pages || 1);
      renderRows();
      setText('dsCount', pageData.total_filtered_rows.toLocaleString('en-IN') + ' matching rows');
      setText('dsPageLabel', 'Page ' + st.page + ' / ' + st.totalPages);
      var prev = $('dsPrevBtn'), next = $('dsNextBtn');
      if (prev) prev.disabled = st.page <= 1;
      if (next) next.disabled = st.page >= st.totalPages;
      setText('dsQualValid', summary.row_count.toLocaleString('en-IN'));
      setText('dsQualBrands', String(summary.unique_brands));
      setText('dsQualModels', String(summary.unique_models));
      setText('dsValidBadge', summary.row_count.toLocaleString('en-IN') + ' valid · ' + (summary.license || 'Apache-2.0').split(' ')[0]);
      setText('dsSideRows', summary.row_count.toLocaleString('en-IN') + ' · ' + summary.column_count + ' cols');

      var errs = (sample.rows || []).map(function (r) { return fin(r.ols_error_inr); }).filter(function (v) { return v !== null; });
      if (errs.length) {
        var lo = Math.min.apply(null, errs), hi = Math.max.apply(null, errs), nb = 8, w = (hi - lo) / nb || 1;
        var bins = new Array(nb).fill(0);
        errs.forEach(function (e) { bins[Math.min(nb - 1, Math.floor((e - lo) / w))]++; });
        chart('dsErrorChart', {
          kind: 'bars', title: 'OLS residual distribution', subtitle: errs.length + ' filtered rows (actual − OLS prediction)',
          height: 240,
          categories: bins.map(function (_, i) { return compactINR(lo + w * i); }),
          y: { label: 'Rows', format: function (v) { return String(Math.round(v)); }, tooltip: function (v) { return v + ' rows'; } },
          series: [{ name: 'Rows', color: C.turquoise, data: bins.map(function (c, i) {
            var mid = lo + w * (i + 0.5);
            return { label: compactINR(lo + w * i) + ' to ' + compactINR(lo + w * (i + 1)), y: c, color: mid >= 0 ? C.jade : C.coral };
          }) }],
        });
      } else {
        emptyChart('dsErrorChart', 'No residuals to plot for this filter.');
      }
      showStatus(pageData.total_filtered_rows ? 'ok' : 'empty', 'Database explorer · ' + st.rows.length + ' of ' +
        pageData.total_filtered_rows.toLocaleString('en-IN') + ' matching rows (' + summary.row_count.toLocaleString('en-IN') + ' total · synthetic Apache-2.0)');
    }

    function refresh() { guard(fetchRows, refresh); }
    global.filterRows = function () { st.page = 1; debounce('ds_filter', refresh, 220); };
    global.resetFilters = function () {
      var s = $('dsSearch'), c = $('dsCond');
      if (s) s.value = ''; if (c) c.value = 'all';
      st.page = 1; st.sortBy = null; st.clientSort = null; st.sortDir = 'desc';
      document.querySelectorAll('.nx-sort-arrow').forEach(function (a) { a.textContent = 'unfold_more'; });
      refresh();
    };
    global.sortRows = function (col, btn) {
      var key = SORT_MAP[col] || CLIENT_SORT[col];
      if (!key) return;
      var same = (st.sortBy === key || st.clientSort === key);
      st.sortDir = same && st.sortDir === 'desc' ? 'asc' : 'desc';
      document.querySelectorAll('.nx-sort-arrow').forEach(function (a) { a.textContent = 'unfold_more'; });
      var arrow = btn && btn.querySelector('.nx-sort-arrow');
      if (arrow) arrow.textContent = st.sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward';
      if (SORT_MAP[col]) { st.sortBy = key; st.clientSort = null; st.page = 1; refresh(); }
      else { st.clientSort = key; renderRows(); }
    };
    global.changeDsPage = function (delta) {
      var next = st.page + delta;
      if (next < 1 || next > st.totalPages) return;
      st.page = next;
      refresh();
    };

    var missingOnlyView = false;
    var lastCoverage = null;

    function renderCoverageDashboard(cov, mkt) {
      lastCoverage = cov;
      var sc = cov.summary_cards || {};
      setText('covChipsetPct', sc.chipset_completeness_pct + '%');
      setText('covRamPct', sc.ram_completeness_pct + '%');
      setText('covBatteryPct', sc.battery_completeness_pct + '%');
      setText('covCondPct', sc.condition_completeness_pct + '%');
      setText('covLaunchPct', sc.launch_price_completeness_pct + '%');
      setText('covCatalogSpread', sc.brand_coverage + ' / ' + sc.model_coverage + ' / ' + sc.regional_variant_coverage);
      setText('covEligible', String(sc.eligible_missing_chipset));
      setText('covEnriched', String(sc.successfully_enriched_logs));
      setText('covUnresolved', String(sc.unresolved_entries));
      setText('covConflicts', String(sc.total_conflicts));
      setText('covProviderCount', 'DB Sources: ' + sc.source_coverage + ' · Providers: ' + (cov.providers || []).length);

      var fields = (cov.fields || []).filter(function (f) { return !missingOnlyView || f.missing_values > 0 || f.completeness_pct < 100; });
      setHTML('covFieldsList', fields.length ? fields.map(function (f) {
        return '<div class="space-y-1">' +
          '<div class="flex justify-between font-mono text-[11px]">' +
          '<span><strong>' + esc(f.field) + '</strong> <span class="text-on-surface-variant">(' + esc(f.classification) + ')</span></span>' +
          '<span>' + f.present_values + '/' + f.total_records + ' (' + f.completeness_pct + '% · uniq ' + f.unique_values + ')</span></div>' +
          '<div class="h-1.5 rounded-full bg-surface-muted overflow-hidden"><div class="h-full rounded-full bg-emerald" style="width:' + f.completeness_pct + '%"></div></div></div>';
      }).join('') : '<p class="font-mono text-xs text-emerald">All tracked fields have 100% completeness in the current SQLite audit.</p>');

      if (mkt) {
        var provNote = (mkt.providers || []).map(function (p) {
          var st = p.status || (p.configured ? 'connected' : 'missing_credentials');
          var labelMap = {
            connected: 'Connected',
            disabled: 'Disabled',
            missing_credentials: 'Missing credentials',
            authentication_failed: 'Authentication failed',
            rate_limited: 'Rate limited',
            temporarily_unavailable: 'Temporarily unavailable',
          };
          return p.provider_name + ': ' + (labelMap[st] || st);
        }).join(' · ');
        setText('covMarketplaceNote', (mkt.training_target_isolation_note || '') + ' (' + provNote + ')');
      }
    }

    async function loadCoverage() {
      try {
        var res = await Promise.all([api.get('/api/phones/data-coverage'), api.get('/api/marketplace/listings')]);
        renderCoverageDashboard(res[0], res[1]);
      } catch (_) {}
    }

    global.toggleMissingSpecsView = function () {
      missingOnlyView = !missingOnlyView;
      var btn = $('dsMissingToggleBtn');
      if (btn) btn.textContent = missingOnlyView ? 'Show All Fields' : 'Inspect Missing Specs';
      if (lastCoverage) renderCoverageDashboard(lastCoverage, null);
    };

    global.runCatalogEnrichment = function () {
      guard(async function () {
        showStatus('loading', 'Running priority specification enrichment against registered providers…');
        var res = await api.post('/api/phones/enrich', { force: false });
        await loadCoverage();
        showStatus('ok', 'Enrichment complete · Eligible missing: ' + res.eligible_for_enrichment +
          ' · Enriched: ' + res.successfully_enriched + ' · Conflicts logged: ' + res.total_data_conflicts +
          ' · Catalog entries: ' + res.total_catalog_variants);
      });
    };

    loadCoverage();
    refresh();
  }

  // =========================================================================
  // 9. MARKET / DATASET INTELLIGENCE
  // =========================================================================
  function initMarketIntelligence() {
    var FILTERS = [
      { id: 'mktBrandFilter', key: 'brand', opt: 'brands', label: function (v) { return v; } },
      { id: 'mktStorageFilter', key: 'storage_gb', opt: 'storage_options_gb', label: function (v) { return v + ' GB'; } },
      { id: 'mktAgeFilter', key: 'age_years', opt: 'age_options_years', label: function (v) { return v + ' yrs'; } },
      { id: 'mktConditionFilter', key: 'condition', opt: 'conditions', label: function (v) { return v; } },
      { id: 'mktCityFilter', key: 'city', opt: 'cities', label: function (v) { return v; } },
    ];
    var populated = false;
    var CHART_IDS = ['marketScatter', 'storageChart', 'mktBrandChart', 'mktConditionChart', 'mktBatteryChart', 'mktDistChart', 'mktAgeGroupChart', 'mktCompositionChart'];

    function populate(af) {
      if (populated || !af) return;
      FILTERS.forEach(function (f) {
        var el = $(f.id);
        if (!el) return;
        var first = el.options[0] ? el.options[0].outerHTML : '<option value="all">All</option>';
        el.innerHTML = first + (af[f.opt] || []).map(function (v) { return '<option value="' + esc(v) + '">' + esc(f.label(v)) + '</option>'; }).join('');
      });
      populated = true;
    }

    function params() {
      var p = {};
      FILTERS.forEach(function (f) { var v = val(f.id, 'all'); if (v && v !== 'all') p[f.key] = v; });
      return p;
    }

    function activeLabel(p) {
      var keys = Object.keys(p);
      return keys.length ? keys.map(function (k) { return k.replace('_gb', '').replace('_years', '') + '=' + p[k]; }).join(' · ') : 'all records';
    }

    async function load() {
      var p = params();
      var data = await api.get('/api/market/insights', p);
      populate(data.available_filters);
      var stats = require(data, 'dataset_statistics');
      setText('mktHeading', data.display_heading || 'Dataset Intelligence');
      setText('mktListings', stats.row_count.toLocaleString('en-IN'));
      setText('mktSideCount', stats.total_dataset_rows.toLocaleString('en-IN') + ' records');
      var banner = $('mktStateBanner');

      if (data.empty) {
        ['mktMeanPrice', 'mktMedian', 'mktStdPrice'].forEach(function (id) { setText(id, '—'); });
        setText('segNote', '0 of ' + stats.total_dataset_rows.toLocaleString('en-IN') + ' records · ' + activeLabel(p));
        if (banner) banner.classList.remove('hidden');
        setText('mktStateBannerText', 'No records match the current filter combination (' + activeLabel(p) + '). Broaden or reset a filter.');
        CHART_IDS.forEach(function (id) { emptyChart(id, 'No records match the selected filters.'); });
        setHTML('mktInsightsList', (data.deterministic_insights || []).map(function (s) { return '<li>• ' + esc(s) + '</li>'; }).join(''));
        showStatus('empty', 'No matching records for ' + activeLabel(p) + '.', resetAll);
        return;
      }

      setText('mktMeanPrice', fmtINR(stats.mean_price_inr));
      setText('mktMedian', fmtINR(stats.median_price_inr));
      setText('mktStdPrice', fmtINR(stats.std_price_inr));
      setText('mktSideStd', 'σ ' + fmtINR(stats.std_price_inr));
      setText('segNote', stats.row_count.toLocaleString('en-IN') + ' of ' + stats.total_dataset_rows.toLocaleString('en-IN') + ' records · ' + activeLabel(p));
      if (banner) {
        banner.classList.toggle('hidden', !data.limited_data);
        if (data.limited_data) setText('mktStateBannerText', 'Limited sample: only ' + stats.row_count + ' record(s) match. Charts below may not be representative.');
      }

      // 01 Scatter + OLS/GD reference lines
      var curve = data.ols_reference_curve || [];
      chart('marketScatter', {
        kind: 'line', title: 'Resale price vs device age', subtitle: (data.scatter_sample || []).length + ' sampled rows · lines at median storage ' + (curve[0] ? curve[0].storage_gb + ' GB' : ''),
        x: { label: 'Device age (years)', min: 0, max: 5, ticks: [0, 1, 2, 3, 4, 5], format: function (v) { return v + 'y'; } },
        y: Object.assign({ label: 'Resale price (INR)' }, inrAxis), zero: true,
        series: [
          { name: 'Dataset rows', color: C.champagne, kind: 'points', dotR: 3.6, data: cleanXY((data.scatter_sample || []).map(function (s) { return { x: s.age_years, y: s.price_inr, label: s.brand + ' ' + s.model }; })) },
          { name: 'SciPy OLS', color: C.coral, width: 3, data: cleanXY(curve.map(function (c) { return { x: c.age_years, y: c.ols_price_inr }; })) },
          { name: 'NumPy GD', color: C.turquoise, dash: '6 5', data: cleanXY(curve.map(function (c) { return { x: c.age_years, y: c.gd_price_inr }; })) },
        ],
      });

      // 02 Storage
      chart('storageChart', {
        kind: 'bars', title: 'Average resale by storage tier', subtitle: 'Mean INR per storage capacity',
        categories: data.by_storage.map(function (s) { return s.storage_gb + ' GB'; }),
        y: Object.assign({ label: 'Mean price' }, inrAxis),
        series: [{ name: 'Mean price', color: C.emerald, data: cleanBars(data.by_storage.map(function (s, i) {
          return { label: s.storage_gb + ' GB (n=' + s.count + ', median ' + fmtINR(s.median_price_inr) + ')', y: s.avg_price_inr, color: [C.mint, C.jade, C.emerald, C.turquoise, C.gold][i % 5] };
        })) }],
      });

      // 03 Brand
      chart('mktBrandChart', {
        kind: 'bars', title: 'Average resale price by brand', subtitle: 'Sorted high → low · hover for median & n',
        categories: data.by_brand.map(function (b) { return b.brand; }),
        y: Object.assign({ label: 'Mean price' }, inrAxis),
        series: [{ name: 'Mean price', color: C.tangerine, data: cleanBars(data.by_brand.map(function (b, i) {
          return { label: b.brand + ' (n=' + b.count + ', median ' + fmtINR(b.median_price_inr) + ')', y: b.avg_price_inr, color: BRAND_COLORS[i % BRAND_COLORS.length] };
        })) }],
      });

      // 04 Condition
      var condColor = { Excellent: C.emerald, Good: C.gold, Fair: C.tangerine, Poor: C.ruby };
      chart('mktConditionChart', {
        kind: 'bars', title: 'Average resale by physical condition',
        categories: data.by_condition.map(function (c) { return c.condition; }),
        y: Object.assign({ label: 'Mean price' }, inrAxis),
        series: [{ name: 'Mean price', color: C.ruby, data: cleanBars(data.by_condition.map(function (c) {
          return { label: c.condition + ' (n=' + c.count + ', ' + c.share_pct + '%)', y: c.avg_price_inr, color: condColor[c.condition] || C.coral };
        })) }],
      });

      // 05 Battery
      chart('mktBatteryChart', {
        kind: 'line', title: 'Battery health vs average resale', subtitle: 'Mean & median per battery-health bucket',
        x: { label: 'Battery health bucket', ticks: data.by_battery_health.map(function (_, i) { return i; }), format: function (i) { var b = data.by_battery_health[i]; return b ? b.bucket : ''; } },
        y: Object.assign({ label: 'INR' }, inrAxis), zero: true,
        series: [
          { name: 'Mean', color: C.emerald, area: true, dots: true, data: cleanXY(data.by_battery_health.map(function (b, i) { return { x: i, y: b.avg_price_inr, label: b.bucket + ' (n=' + b.count + ')' }; })) },
          { name: 'Median', color: C.gold, dash: '5 4', dots: true, data: cleanXY(data.by_battery_health.map(function (b, i) { return { x: i, y: b.median_price_inr }; })) },
        ],
      });

      // 06 Distribution
      chart('mktDistChart', {
        kind: 'bars', title: 'Resale price distribution', subtitle: 'Histogram of filtered records',
        categories: data.price_distribution.map(function (d) { return d.range_label; }),
        y: { label: 'Records', format: function (v) { return String(Math.round(v)); }, tooltip: function (v) { return v + ' records'; } },
        series: [{ name: 'Records', color: C.turquoise, data: cleanBars(data.price_distribution.map(function (d) { return { label: d.range_label, y: d.count }; })) }],
      });

      // 07 Age group
      chart('mktAgeGroupChart', {
        kind: 'line', title: 'Average & median price by age cohort',
        x: { label: 'Device age (years)', format: function (v) { return v + 'y'; } },
        y: Object.assign({ label: 'INR' }, inrAxis), zero: true,
        series: [
          { name: 'Mean', color: C.tangerine, area: true, dots: true, data: cleanXY(data.by_age.map(function (a) { return { x: a.age_years, y: a.avg_price_inr, label: 'n=' + a.count }; })) },
          { name: 'Median', color: C.ruby, dash: '5 4', dots: true, data: cleanXY(data.by_age.map(function (a) { return { x: a.age_years, y: a.median_price_inr }; })) },
        ],
      });

      // 08 Composition
      chart('mktCompositionChart', {
        kind: 'bars', title: 'Dataset composition by brand', subtitle: '% share of filtered records',
        categories: data.by_brand.map(function (b) { return b.brand; }),
        y: { label: 'Share (%)', format: function (v) { return v.toFixed(0) + '%'; }, tooltip: function (v) { return v.toFixed(2) + '%'; } },
        series: [{ name: 'Share', color: C.emerald, data: cleanBars(data.by_brand.map(function (b, i) {
          return { label: b.brand + ' (' + b.count + ' rows)', y: b.share_pct, color: BRAND_COLORS[i % BRAND_COLORS.length] };
        })) }],
      });

      setHTML('mktInsightsList', (data.deterministic_insights || []).map(function (s) { return '<li class="flex gap-2"><span class="text-mint">•</span><span>' + esc(s) + '</span></li>'; }).join(''));
      getMetrics().then(function (m) { setText('mktBaselineR2Note', '2-feature OLS held-out R²: ' + m.baseline.ols.held_out_test.r2.toFixed(4)); }).catch(function () {});
      showStatus(data.limited_data ? 'empty' : 'ok', (data.display_heading || 'Dataset Intelligence') + ' · ' + data.source_label + ' · ' + stats.row_count.toLocaleString('en-IN') + ' records in slice');
    }

    function refresh() { guard(load, refresh); }
    function resetAll() { FILTERS.forEach(function (f) { var el = $(f.id); if (el) el.value = 'all'; }); refresh(); }
    global.applyMarketFilters = function () { debounce('mkt', refresh, 160); };
    global.resetMarketFilters = resetAll;
    global.filterSegment = function (seg) { var el = $('mktBrandFilter'); if (el) el.value = seg === 'all' ? 'all' : el.value; refresh(); };
    refresh();
  }

  // =========================================================================
  // 10. MATHEMATICAL PLAYGROUND
  // =========================================================================
  function initMathPlayground() {
    var DEFAULTS = { mathLr: '0.08', mathIter: '300', mathAge: '2.0', mathStorage: '128', mb0: '20000', mb1: '0', mb2: '0' };

    function readControls() {
      return {
        lr: parseFloat(val('mathLr', DEFAULTS.mathLr)),
        it: parseInt(val('mathIter', DEFAULTS.mathIter), 10),
        age: parseFloat(val('mathAge', DEFAULTS.mathAge)),
        gb: parseInt(val('mathStorage', DEFAULTS.mathStorage), 10),
        b0: parseFloat(val('mb0', DEFAULTS.mb0)),
        b1: parseFloat(val('mb1', DEFAULTS.mb1)),
        b2: parseFloat(val('mb2', DEFAULTS.mb2)),
      };
    }

    async function run() {
      var c = readControls();
      setText('mathStatusBadge', 'Running isolated NumPy solver…');
      var data = await api.post('/api/math/experiment', {
        learning_rate: c.lr, iterations: c.it, age_years: c.age, storage_gb: c.gb,
        initial_intercept_inr: c.b0, initial_age_coeff_inr: c.b1, initial_storage_coeff_inr: c.b2,
      });
      var div = !!data.diverged;
      var warnings = data.warnings || [];
      var wb = $('mathWarnBanner');
      if (wb) {
        wb.classList.toggle('hidden', !warnings.length);
        wb.className = wb.className.replace(/border-(ruby|gold)\/50/, div ? 'border-ruby/50' : 'border-gold/50');
      }
      setText('mathWarnText', warnings.join(' '));

      var badge = $('mathStatusBadge');
      if (badge) {
        badge.className = 'nx-status ' + (div ? 'nx-status--error' : data.converged ? 'nx-status--ok' : 'nx-status--warn');
        badge.textContent = div ? 'Diverged — unstable α' : data.converged ? 'Converged · ' + data.stop_reason.replace(/_/g, ' ') : 'Stopped at max iterations';
      }

      setText('mathEq', div ? 'Diverged — coefficients exploded (no valid equation)' : data.equation);
      setText('mathOlsRefEq', data.ols_reference_equation);
      setText('mathSampleLabel', 'GD prediction · ' + c.age + 'y × ' + c.gb + ' GB');
      setText('mathSample', div ? 'invalid' : data.experiment_prediction_formatted);
      setText('mathOlsSample', data.ols_reference_formatted);
      setText('mathDrift', div ? '∞ (diverged)' : fmtINR(data.prediction_diff_from_ols_inr, true));
      var fl = fin(data.final_loss);
      setText('mathR2', data.iterations_completed + ' · J=' + (fl === null ? '∞' : fl > 1e4 ? fl.toExponential(2) : fl.toFixed(6)));

      // Chart 1 — loss (log10 when diverging so the curve stays readable)
      var useLog = div || data.loss_history.some(function (h) { return fin(h.loss) !== null && h.loss > 10; });
      var lossPts = cleanXY(data.loss_history.map(function (h) {
        var l = fin(h.loss);
        return { x: h.iteration, y: l === null || l <= 0 ? null : (useLog ? Math.log10(l) : l) };
      }));
      chart('mathChart', {
        kind: 'line', title: useLog ? 'log₁₀ J(θ) vs iteration (diverging)' : 'Cost J(θ) vs iteration',
        subtitle: 'α = ' + c.lr + ' · ' + data.iterations_completed + ' iterations',
        x: { label: 'Iteration' },
        y: { label: useLog ? 'log₁₀ J(θ)' : 'J(θ)', format: function (v) { return v.toFixed(useLog ? 1 : 3); }, tooltip: function (v) { return useLog ? '10^' + v.toFixed(2) : v.toFixed(6); } },
        series: [{ name: div ? 'Diverging cost' : 'Cost J(θ)', color: div ? C.ruby : C.emerald, area: !div, data: lossPts }],
      });

      // Chart 2 — parameter trajectories (raw INR; normalised by OLS reference so all three share one axis)
      var ref = data.ols_reference_coefficients;
      function rel(v, r) { var n = fin(v); return n === null || !r ? null : n / r; }
      var ph = data.parameter_history || [];
      var capped = function (arr) { return cleanXY(arr).filter(function (p) { return Math.abs(p.y) < 50; }); };
      chart('mathParamChart', {
        kind: 'line', title: 'Parameter trajectory relative to OLS optimum', subtitle: '1.0 = exact SciPy OLS coefficient · values beyond ±50× hidden',
        x: { label: 'Iteration' },
        y: { label: 'θ / θ_OLS', format: function (v) { return v.toFixed(2) + '×'; }, tooltip: function (v) { return v.toFixed(4) + '× OLS'; } },
        series: [
          { name: 'b₀ / b₀(OLS)', color: C.gold, data: capped(ph.map(function (p) { return { x: p.iteration, y: rel(p.b0_intercept, ref.b0_intercept) }; })) },
          { name: 'b₁ / b₁(OLS)', color: C.ruby, data: capped(ph.map(function (p) { return { x: p.iteration, y: rel(p.b1_age_years, ref.b1_age_years) }; })) },
          { name: 'b₂ / b₂(OLS)', color: C.emerald, dash: '5 4', data: capped(ph.map(function (p) { return { x: p.iteration, y: rel(p.b2_storage_gb, ref.b2_storage_gb) }; })) },
          { name: 'OLS optimum', color: C.champagne, dash: '3 4', width: 1.2, data: ph.length ? [{ x: ph[0].iteration, y: 1 }, { x: ph[ph.length - 1].iteration, y: 1 }] : [] },
        ],
        emptyText: 'Parameters exploded beyond the plotting range — reduce the learning rate.',
      });

      // Chart 3 — prediction comparison
      var bars = [{ label: 'SciPy OLS (analytical)', y: data.ols_reference_prediction_inr, color: C.coral }];
      if (!div && fin(data.experiment_prediction_inr) !== null) bars.push({ label: 'Your GD experiment', y: data.experiment_prediction_inr, color: C.turquoise });
      chart('mathPredChart', {
        kind: 'bars', title: 'Prediction at ' + c.age + 'y · ' + c.gb + ' GB', subtitle: div ? 'Experiment omitted: diverged prediction is not a number you should trust' : '|Δ| = ' + fmtINR(data.prediction_diff_from_ols_inr, true),
        height: 220, categories: bars.map(function (b) { return b.label; }),
        y: Object.assign({ label: 'INR' }, inrAxis),
        series: [{ name: 'Prediction', color: C.turquoise, data: cleanBars(bars) }],
      });

      showStatus(div ? 'invalid_input' : 'ok', 'Isolated NumPy GD sandbox · production model untouched (production_model_modified=' + data.production_model_modified + ') · OLS reference ' + data.ols_reference_formatted);
    }

    function syncLabels() {
      var c = readControls();
      setText('mathLrVal', c.lr.toFixed(3));
      setText('mathIterVal', String(c.it));
      setText('mathAgeVal', c.age.toFixed(1) + 'y');
      setText('mb0Val', fmtINR(c.b0));
      setText('mb1Val', (c.b1 < 0 ? '−' : '') + fmtINR(Math.abs(c.b1)) + '/yr');
      setText('mb2Val', (c.b2 < 0 ? '−₹' : '₹') + Math.abs(c.b2) + '/GB');
    }

    global.updateMath = function () { syncLabels(); debounce('math_exp', function () { guard(run, global.updateMath); }, 240); };
    global.applyMathPreset = function (lr, it) {
      var l = $('mathLr'), i = $('mathIter');
      if (l) l.value = String(lr);
      if (i) i.value = String(it);
      global.updateMath();
    };
    global.resetMath = function () {
      Object.keys(DEFAULTS).forEach(function (id) { var el = $(id); if (el) el.value = DEFAULTS[id]; });
      global.updateMath();
    };
    global.updateMath();
  }

  // =========================================================================
  // 11. MODEL RETRAINING
  // =========================================================================
  function initModelRetraining() {
    var lastCandidateId = null;
    var stageGrid = $('stageGrid');

    function log(msg) {
      var el = $('pipeLog');
      if (!el) return;
      if (el.getAttribute('data-started') !== '1') { el.innerHTML = ''; el.setAttribute('data-started', '1'); }
      var p = document.createElement('p');
      p.textContent = '[' + new Date().toLocaleTimeString() + '] ' + msg;
      el.appendChild(p);
      el.scrollTop = el.scrollHeight;
    }
    function setStages(n, state) {
      document.querySelectorAll('.stage-card').forEach(function (c, i) { c.setAttribute('data-state', i < n ? 'done' : (i === n ? state : 'pending')); });
      var pctDone = Math.round(n / 8 * 100);
      var bar = $('pipeProgress');
      if (bar) bar.style.width = pctDone + '%';
      setText('pipeProgressText', pctDone + '%');
    }

    if (stageGrid && !$('retrainCsvInput')) {
      var controls = document.createElement('div');
      controls.className = 'flex flex-wrap items-center gap-3 pt-4';
      controls.innerHTML =
        '<input id="retrainCsvInput" type="file" accept=".csv" class="text-xs font-mono text-warm-white file:mr-3 file:py-1.5 file:px-4 file:rounded-full file:border-0 file:bg-champagne file:text-deep-ink file:font-semibold" />' +
        '<button id="validateCsvBtn" type="button" class="px-4 py-1.5 rounded-full bg-white/10 border border-white/20 text-xs font-mono text-warm-white hover:border-mint">Validate CSV</button>' +
        '<button id="promoteCandBtn" type="button" disabled class="px-4 py-1.5 rounded-full bg-emerald/40 text-xs font-mono text-warm-white disabled:opacity-40">Promote candidate</button>' +
        '<span class="font-mono text-[10.5px] text-on-ink-muted">Required columns: age_years, storage_gb, estimated_resale_price_inr</span>';
      stageGrid.parentNode.insertBefore(controls, stageGrid);

      $('validateCsvBtn').onclick = async function () {
        var file = $('retrainCsvInput').files[0];
        if (!file) { showStatus('invalid_input', 'Choose a CSV file first.'); return; }
        showStatus('loading', 'Validating ' + file.name + '…');
        log('Validating ' + file.name);
        try {
          var res = await api.upload('/api/dataset/validate', file);
          if (res.is_valid) { setStages(2, 'pending'); log('Valid: ' + res.report.valid_rows + '/' + res.report.original_rows + ' rows'); showStatus('ok', 'CSV valid: ' + res.report.valid_rows + '/' + res.report.original_rows + ' rows.'); }
          else { log('Rejected: ' + (res.errors || []).join('; ')); showStatus('invalid_input', 'CSV rejected: ' + (res.errors || []).join('; ')); }
        } catch (err) { log('Error: ' + err.message); showError(err); }
      };

      $('promoteCandBtn').onclick = async function () {
        if (!lastCandidateId) return;
        if (!global.confirm('Promote candidate ' + lastCandidateId + ' to production? This replaces the active models.')) return;
        showStatus('loading', 'Promoting candidate ' + lastCandidateId + '…');
        try {
          var res = await api.post('/api/retrain/promote', { candidate_id: lastCandidateId });
          setStages(8, 'done');
          log('Promoted ' + res.active_model_version);
          setText('pipeStatus', 'Active: ' + res.active_model_version);
          showStatus('ok', 'Promoted ' + res.active_model_version + ' to active production artifacts.');
          cache = {};
          loadHistory();
        } catch (err) { showError(err); }
      };
    }

    async function loadHistory() {
      var res = await Promise.all([api.get('/api/training/history'), api.get('/api/models/versions'), getMetrics()]);
      var h = res[0], v = res[1], m = res[2];
      var olsT = m.baseline.ols.held_out_test;
      setText('pipeStatus', 'Active: ' + (h.active_model_version || 'none') + ' · ' + v.count + ' DB versions');
      setText('rtProdVer', h.active_model_version || m.model_version);
      setText('rtProdSub', 'active production · OLS MAE ' + fmtINR(olsT.mae) + ' · R² ' + olsT.r2.toFixed(4));
      setText('rtProdR2', olsT.r2.toFixed(3));
      setText('rtProdMae', fmtINR(olsT.mae));
      setText('rtProdRows', m.baseline.split_info.total_deploy_rows.toLocaleString('en-IN'));
      showStatus('ok', 'Connected to retraining registry · ' + v.count + ' persisted model version(s) · ' + (h.pending_candidates || []).length + ' pending candidate(s).');
    }

    global.runPipeline = async function () {
      var input = $('retrainCsvInput');
      var file = input && input.files && input.files[0];
      if (!file) { showStatus('invalid_input', 'Select a compatible INR CSV (age_years, storage_gb, estimated_resale_price_inr) before training a candidate.'); return; }
      setStages(0, 'running');
      log('Uploading ' + file.name + ' for isolated candidate training');
      showStatus('loading', 'Training isolated candidate OLS + GD models from ' + file.name + '…');
      try {
        var res = await api.upload('/api/retrain', file);
        lastCandidateId = res.candidate_id;
        setStages(7, 'running');
        log('Candidate ' + res.model_version + ' trained · OLS test MAE ' + fmtINR(res.candidate_metrics.ols_test.mae));
        var b = $('promoteCandBtn');
        if (b) { b.disabled = false; b.className = 'px-4 py-1.5 rounded-full bg-emerald text-xs font-mono text-white hover:bg-jade'; }
        setText('rtCandVer', res.model_version);
        setText('regV25Note', 'OLS test MAE ' + fmtINR(res.candidate_metrics.ols_test.mae) + ' · R² ' + Number(res.candidate_metrics.ols_test.r2).toFixed(4));
        var rb = $('regV25'); if (rb) { rb.className = 'nx-status nx-status--ok'; rb.textContent = 'ready'; }
        showStatus('ok', res.message + ' Candidate ID: ' + res.candidate_id + ' (active model untouched).');
      } catch (err) { setStages(0, 'pending'); log('Error: ' + err.message); showError(err, global.runPipeline); }
    };

    guard(loadHistory, function () { guard(loadHistory); });
  }

  // =========================================================================
  // Shared navigation helpers (overview uses inline versions too)
  // =========================================================================
  if (typeof global.toggleMoreTools !== 'function') {
    global.toggleMoreTools = function () { var m = $('moreToolsMenu'); if (m) m.classList.toggle('hidden'); };
  }
  if (typeof global.toggleMobileDrawer !== 'function') {
    global.toggleMobileDrawer = function () { var d = $('mobileDrawer'); if (d) d.classList.toggle('hidden'); };
  }

  function bootstrap() {
    var theme = (document.body && document.body.getAttribute('data-nx-theme')) || '';
    var map = {
      overview: initOverview, simulator: initPriceSimulator, advanced: initAdvancedValuation, fairdeal: initFairDeal,
      depreciation: initDepreciation, laboratory: initModelLaboratory, explainable: initExplainableAI, dataset: initDatasetExplorer,
      market: initMarketIntelligence, math: initMathPlayground, retraining: initModelRetraining,
    };
    if (map[theme]) {
      try { map[theme](); } catch (err) { showStatus('error', 'Screen initialisation failed: ' + err.message); }
    }
  }

  global.NexusBackend = { showStatus: showStatus, chart: chart };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bootstrap);
  else bootstrap();
})(window);
