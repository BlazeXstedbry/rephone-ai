/**
 * RePhone AI — Consumer Homepage Valuation Controller
 * Uses the existing FastAPI endpoints via window.RePhoneAPI:
 *   - GET  /api/phones/brands
 *   - GET  /api/phones/filters
 *   - GET  /api/phones/search
 *   - POST /api/predict/advanced
 */
(function () {
  'use strict';

  var api = window.RePhoneAPI || window.api;

  var state = {
    step: 1, // 1 = select phone, 2 = condition, 3 = result
    brands: [],
    cities: [],
    selectedBrand: '',
    brandPhones: [],
    models: [],
    selectedModel: '',
    variants: [],
    selectedPhone: null,

    // Step 2 inputs
    ageYears: 1.5,
    condition: 'Good',
    screenCrack: 'No',
    scratches: 'Minor',
    batteryHealthPct: 85,
    batteryUnknown: false,

    // Optional details (only sent when user expands/sets them)
    optionalOpen: false,
    box: false,
    charger: false,
    invoice: false,
    warranty: false,
    repairHistory: 'None',
    city: '',

    isLoadingBrands: false,
    isLoadingModels: false,
    isCalculating: false,
    lastResult: null,
  };

  var els = {};

  function qs(id) {
    return document.getElementById(id);
  }

  function cacheElements() {
    els.step1Indicator = qs('step1Indicator');
    els.step2Indicator = qs('step2Indicator');
    els.stepBar = qs('stepBar');

    els.panelStep1 = qs('panelStep1');
    els.panelStep2 = qs('panelStep2');
    els.panelResult = qs('panelResult');

    els.formAlert = qs('formAlert');
    els.formAlertText = qs('formAlertText');
    els.formAlertAction = qs('formAlertAction');

    els.brandGrid = qs('brandGrid');
    els.brandLoadingNote = qs('brandLoadingNote');
    els.modelGroup = qs('modelGroup');
    els.modelSelect = qs('modelSelect');
    els.variantGroup = qs('variantGroup');
    els.variantGrid = qs('variantGrid');
    els.step1SelectedNote = qs('step1SelectedNote');
    els.toStep2Btn = qs('toStep2Btn');

    els.selectedPhoneTitle = qs('selectedPhoneTitle');
    els.selectedPhoneMeta = qs('selectedPhoneMeta');
    els.changePhoneBtn = qs('changePhoneBtn');
    els.backToStep1Btn = qs('backToStep1Btn');

    els.agePills = qs('agePills');
    els.conditionGrid = qs('conditionGrid');
    els.screenCrackPills = qs('screenCrackPills');
    els.scratchesPills = qs('scratchesPills');
    els.batteryRange = qs('batteryRange');
    els.batteryValueLabel = qs('batteryValueLabel');
    els.batteryUnknownCheck = qs('batteryUnknownCheck');

    els.optionalToggleBtn = qs('optionalToggleBtn');
    els.optionalBody = qs('optionalBody');
    els.optBox = qs('optBox');
    els.optCharger = qs('optCharger');
    els.optInvoice = qs('optInvoice');
    els.optWarranty = qs('optWarranty');
    els.optRepair = qs('optRepair');
    els.optCity = qs('optCity');

    els.calculateBtn = qs('calculateBtn');
    els.calculateBtnText = qs('calculateBtnText');
    els.calculateSpinner = qs('calculateSpinner');

    els.resultSentence = qs('resultSentence');
    els.resultPrice = qs('resultPrice');
    els.resultRange = qs('resultRange');
    els.resultSummaryList = qs('resultSummaryList');
    els.resultFactorList = qs('resultFactorList');
    els.checkAnotherBtn = qs('checkAnotherBtn');
    els.editConditionBtn = qs('editConditionBtn');
  }

  function showAlert(message, type, retryFn) {
    if (!els.formAlert) return;
    els.formAlert.className = 'inline-alert ' + (type === 'info' ? 'is-info' : 'is-error');
    els.formAlertText.textContent = message;
    if (retryFn) {
      els.formAlertAction.hidden = false;
      els.formAlertAction.onclick = retryFn;
    } else {
      els.formAlertAction.hidden = true;
      els.formAlertAction.onclick = null;
    }
    els.formAlert.hidden = false;
  }

  function clearAlert() {
    if (els.formAlert) els.formAlert.hidden = true;
  }

  function setStep(stepNum) {
    state.step = stepNum;
    clearAlert();

    els.panelStep1.hidden = stepNum !== 1;
    els.panelStep2.hidden = stepNum !== 2;
    els.panelResult.hidden = stepNum !== 3;
    els.stepBar.hidden = stepNum === 3;

    els.step1Indicator.classList.toggle('is-active', stepNum === 1);
    els.step1Indicator.classList.toggle('is-complete', stepNum > 1);
    els.step2Indicator.classList.toggle('is-active', stepNum === 2);
    els.step2Indicator.classList.toggle('is-complete', stepNum > 2);

    if (stepNum === 2 && state.selectedPhone) {
      var p = state.selectedPhone;
      els.selectedPhoneTitle.textContent = p.brand + ' ' + p.model;
      els.selectedPhoneMeta.textContent = formatVariantLabel(p);
    }
  }

  function formatVariantLabel(phone) {
    var parts = [];
    if (phone.ram_gb) parts.push(phone.ram_gb + ' GB RAM');
    if (phone.storage_gb) parts.push(phone.storage_gb + ' GB Storage');
    return parts.join(' · ') || 'Standard variant';
  }

  function formatAgeLabel(years) {
    var num = Number(years);
    if (num <= 0.5) return 'Less than 6 months';
    if (num === 1) return '1 year old';
    if (num >= 5) return '5+ years old';
    return num + ' years old';
  }

  function formatBatteryLabel(pct) {
    if (pct >= 90) return pct + '% — Excellent';
    if (pct >= 80) return pct + '% — Good';
    if (pct >= 70) return pct + '% — Fair';
    return pct + '% — Weak';
  }

  /* ===========================
     Data Loading
     =========================== */
  async function loadInitialCatalog() {
    if (!api) {
      showAlert('Valuation service could not be initialized. Please refresh the page.', 'error');
      return;
    }
    state.isLoadingBrands = true;
    els.brandLoadingNote.hidden = false;
    els.brandGrid.innerHTML = '';
    clearAlert();

    try {
      var results = await Promise.all([
        api.get('/api/phones/brands'),
        api.get('/api/phones/filters').catch(function () { return null; }),
      ]);

      var brandRes = results[0];
      var filterRes = results[1];

      state.brands = (brandRes && Array.isArray(brandRes.brands)) ? brandRes.brands : [];
      state.cities = (filterRes && Array.isArray(filterRes.cities)) ? filterRes.cities : [];

      renderBrands();
      renderCities();
    } catch (err) {
      showAlert(
        'We could not load the phone list right now. Please check your connection and try again.',
        'error',
        loadInitialCatalog
      );
    } finally {
      state.isLoadingBrands = false;
      els.brandLoadingNote.hidden = true;
    }
  }

  function renderBrands() {
    els.brandGrid.innerHTML = '';
    if (!state.brands.length) {
      showAlert('No smartphone brands are currently available.', 'info', loadInitialCatalog);
      return;
    }

    state.brands.forEach(function (item) {
      var brandName = item.brand;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'choice-pill' + (state.selectedBrand === brandName ? ' is-selected' : '');
      btn.textContent = brandName;
      btn.setAttribute('aria-pressed', state.selectedBrand === brandName ? 'true' : 'false');
      btn.addEventListener('click', function () {
        selectBrand(brandName);
      });
      els.brandGrid.appendChild(btn);
    });
  }

  function renderCities() {
    if (!els.optCity) return;
    els.optCity.innerHTML = '<option value="">Not specified</option>';
    state.cities.forEach(function (city) {
      var opt = document.createElement('option');
      opt.value = city;
      opt.textContent = city;
      els.optCity.appendChild(opt);
    });
  }

  async function selectBrand(brandName) {
    if (state.selectedBrand === brandName && state.brandPhones.length) return;
    state.selectedBrand = brandName;
    state.selectedModel = '';
    state.selectedPhone = null;
    state.models = [];
    state.variants = [];

    renderBrands();
    updateStep1NextState();
    els.variantGroup.hidden = true;
    els.step1SelectedNote.hidden = true;
    els.modelGroup.hidden = false;
    els.modelSelect.disabled = true;
    els.modelSelect.innerHTML = '<option value="">Loading ' + brandName + ' models…</option>';
    clearAlert();

    try {
      state.isLoadingModels = true;
      var res = await api.get('/api/phones/search', { brand: brandName, page_size: 500 });
      var phones = (res && Array.isArray(res.phones)) ? res.phones : [];
      state.brandPhones = phones;

      var seenModels = {};
      var modelList = [];
      phones.forEach(function (p) {
        if (p.model && !seenModels[p.model]) {
          seenModels[p.model] = true;
          modelList.push(p.model);
        }
      });
      modelList.sort(function (a, b) {
        return a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' });
      });
      state.models = modelList;

      var article = /^[aeiou]/i.test(brandName) ? 'an' : 'a';
      els.modelSelect.innerHTML = '<option value="">Choose ' + article + ' ' + brandName + ' model</option>';
      modelList.forEach(function (modelName) {
        var opt = document.createElement('option');
        opt.value = modelName;
        opt.textContent = modelName;
        els.modelSelect.appendChild(opt);
      });
      els.modelSelect.disabled = false;
      els.modelSelect.focus();
    } catch (err) {
      els.modelSelect.innerHTML = '<option value="">Could not load models</option>';
      showAlert(
        'Could not load models for ' + brandName + '. Please try again.',
        'error',
        function () {
          state.selectedBrand = '';
          selectBrand(brandName);
        }
      );
    } finally {
      state.isLoadingModels = false;
    }
  }

  function selectModel(modelName) {
    state.selectedModel = modelName;
    state.selectedPhone = null;
    els.step1SelectedNote.hidden = true;

    if (!modelName) {
      state.variants = [];
      els.variantGroup.hidden = true;
      updateStep1NextState();
      return;
    }

    var matching = state.brandPhones.filter(function (p) {
      return p.model === modelName;
    });

    // Check if there are multiple distinct regional variants for this model
    var distinctRegions = {};
    matching.forEach(function (p) {
      if (p.regional_variant) distinctRegions[p.regional_variant] = true;
    });
    var showRegion = Object.keys(distinctRegions).length > 1;

    // Deduplicate by (ram_gb, storage_gb, regional_variant), keeping highest completeness
    var byKey = {};
    matching.forEach(function (p) {
      var key = [p.ram_gb || '', p.storage_gb || '', showRegion ? (p.regional_variant || '') : ''].join('|');
      var existing = byKey[key];
      if (!existing || (p.completeness_pct || 0) > (existing.completeness_pct || 0)) {
        byKey[key] = p;
      }
    });

    var variants = Object.keys(byKey).map(function (k) { return byKey[k]; });
    variants.sort(function (a, b) {
      var sDiff = (Number(a.storage_gb) || 0) - (Number(b.storage_gb) || 0);
      if (sDiff !== 0) return sDiff;
      return (Number(a.ram_gb) || 0) - (Number(b.ram_gb) || 0);
    });

    state.variants = variants;
    renderVariants(showRegion);
    els.variantGroup.hidden = false;

    // Auto-select if only one variant exists
    if (variants.length === 1) {
      selectVariant(variants[0]);
    } else {
      updateStep1NextState();
    }
  }

  function renderVariants(showRegion) {
    els.variantGrid.innerHTML = '';
    state.variants.forEach(function (phone) {
      var btn = document.createElement('button');
      btn.type = 'button';
      var isSel = state.selectedPhone && state.selectedPhone.id === phone.id;
      btn.className = 'variant-option' + (isSel ? ' is-selected' : '');
      btn.setAttribute('aria-pressed', isSel ? 'true' : 'false');

      var main = document.createElement('span');
      main.className = 'variant-main';
      main.textContent = (phone.ram_gb ? phone.ram_gb + ' GB RAM · ' : '') + (phone.storage_gb ? phone.storage_gb + ' GB' : 'Standard');

      btn.appendChild(main);

      if (showRegion && phone.regional_variant) {
        var sub = document.createElement('span');
        sub.className = 'variant-sub';
        sub.textContent = phone.regional_variant;
        btn.appendChild(sub);
      }

      btn.addEventListener('click', function () {
        selectVariant(phone, showRegion);
      });
      els.variantGrid.appendChild(btn);
    });
  }

  function selectVariant(phone, showRegion) {
    state.selectedPhone = phone;
    var hasMultiRegion = typeof showRegion === 'boolean'
      ? showRegion
      : new Set(state.variants.map(function (v) { return v.regional_variant; })).size > 1;
    renderVariants(hasMultiRegion);

    els.step1SelectedNote.textContent =
      'Selected: ' + phone.brand + ' ' + phone.model + ' (' + formatVariantLabel(phone) + ')';
    els.step1SelectedNote.hidden = false;
    updateStep1NextState();
  }

  function updateStep1NextState() {
    els.toStep2Btn.disabled = !state.selectedPhone;
  }

  /* ===========================
     Step 2 Controls
     =========================== */
  function syncPillGroupUI(container, val) {
    if (!container) return;
    var buttons = container.querySelectorAll('button[data-value]');
    buttons.forEach(function (btn) {
      var match = String(btn.getAttribute('data-value')) === String(val);
      btn.classList.toggle('is-selected', match);
      btn.setAttribute('aria-pressed', match ? 'true' : 'false');
    });
  }

  function bindPillGroup(container, initialVal, onChange) {
    if (!container) return;
    var buttons = container.querySelectorAll('button[data-value]');
    buttons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var val = btn.getAttribute('data-value');
        syncPillGroupUI(container, val);
        onChange(val);
      });
    });
    syncPillGroupUI(container, initialVal);
  }

  function syncBatteryUI() {
    var unknown = els.batteryUnknownCheck.checked;
    state.batteryUnknown = unknown;
    els.batteryRange.disabled = unknown;
    if (unknown) {
      els.batteryValueLabel.textContent = 'Typical for phone age';
    } else {
      state.batteryHealthPct = Number(els.batteryRange.value);
      els.batteryValueLabel.textContent = formatBatteryLabel(state.batteryHealthPct);
    }
  }

  /* ===========================
     Valuation Request & Result
     =========================== */
  function buildPayload() {
    var p = state.selectedPhone;
    var payload = {
      brand: p.brand,
      model: p.model,
      age_years: Number(state.ageYears),
      storage_gb: Number(p.storage_gb),
      condition: state.condition,
      screen_crack: state.screenCrack,
      scratches: state.scratches,
    };

    // Include verified catalog specifications only when present
    if (p.ram_gb !== null && p.ram_gb !== undefined) payload.ram_gb = Number(p.ram_gb);
    if (p.launch_price_inr !== null && p.launch_price_inr !== undefined) payload.launch_price_inr = Number(p.launch_price_inr);
    if (p.launch_year !== null && p.launch_year !== undefined) payload.launch_year = Number(p.launch_year);
    if (p.processor) payload.processor = String(p.processor);
    if (p.display_hz !== null && p.display_hz !== undefined) payload.display_hz = Number(p.display_hz);
    if (p.camera_mp !== null && p.camera_mp !== undefined) payload.camera_mp = Number(p.camera_mp);

    if (!state.batteryUnknown && Number.isFinite(state.batteryHealthPct)) {
      payload.battery_health_pct = Number(state.batteryHealthPct);
    }

    if (state.optionalOpen) {
      payload.box = state.box ? 'Yes' : 'No';
      payload.charger = state.charger ? 'Yes' : 'No';
      payload.invoice = state.invoice ? 'Yes' : 'No';
      payload.warranty = state.warranty ? 'Yes' : 'No';
      if (state.repairHistory) payload.repair_history = state.repairHistory;
      if (state.city) payload.city = state.city;
    }

    return payload;
  }

  async function calculateValuation() {
    if (!state.selectedPhone || state.isCalculating) return;
    clearAlert();
    state.isCalculating = true;
    els.calculateBtn.disabled = true;
    els.calculateSpinner.hidden = false;
    els.calculateBtnText.textContent = 'Calculating your estimate…';

    try {
      var payload = buildPayload();
      var res = await api.post('/api/predict/advanced', payload);

      if (!res || (res.predicted_price_inr === undefined && !res.formatted_inr)) {
        throw new Error('Unexpected response from valuation service.');
      }

      state.lastResult = res;
      renderResult(res);
      setStep(3);

      var target = qs('valuate');
      if (target) {
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    } catch (err) {
      showAlert(
        'We could not calculate your estimate right now. Please try again in a moment.',
        'error',
        calculateValuation
      );
    } finally {
      state.isCalculating = false;
      els.calculateBtn.disabled = false;
      els.calculateSpinner.hidden = true;
      els.calculateBtnText.textContent = "Calculate My Phone's Value";
    }
  }

  function buildPlainLanguageFactors() {
    var p = state.selectedPhone;
    var factors = [];

    factors.push(
      'Your ' + p.brand + ' ' + p.model + ' (' + formatVariantLabel(p) + ') sets the starting resale baseline.'
    );

    if (state.ageYears <= 1) {
      factors.push('Being relatively new (' + formatAgeLabel(state.ageYears) + ') helps keep its resale value strong.');
    } else if (state.ageYears <= 2.5) {
      factors.push('At ' + formatAgeLabel(state.ageYears) + ', normal year-over-year depreciation is factored into the price.');
    } else {
      factors.push('At ' + formatAgeLabel(state.ageYears) + ', older device age noticeably lowers resale value.');
    }

    if (state.screenCrack === 'Yes') {
      factors.push('A cracked or damaged screen reduces the estimated resale price.');
    } else if (state.condition === 'Excellent' || state.condition === 'Good') {
      factors.push(state.condition + ' physical condition with an intact screen helps preserve resale value.');
    } else {
      factors.push(state.condition + ' physical condition and visible wear are reflected in the estimate.');
    }

    if (!state.batteryUnknown) {
      if (state.batteryHealthPct >= 85) {
        factors.push('Healthy battery capacity (' + state.batteryHealthPct + '%) supports a better resale estimate.');
      } else if (state.batteryHealthPct < 75) {
        factors.push('Lower battery health (' + state.batteryHealthPct + '%) slightly reduces the resale value.');
      }
    }

    if (state.optionalOpen) {
      var extras = [];
      if (state.box) extras.push('original box');
      if (state.charger) extras.push('charger');
      if (state.invoice) extras.push('purchase bill');
      if (state.warranty) extras.push('active warranty');
      if (extras.length) {
        factors.push('Having the ' + extras.join(', ') + ' adds buyer confidence.');
      }
      if (state.repairHistory && state.repairHistory !== 'None') {
        factors.push('Past repair history (' + state.repairHistory + ') is accounted for in the estimate.');
      }
    }

    return factors.slice(0, 4);
  }

  function renderResult(res) {
    var formattedPrice = res.formatted_inr || api.formatINR(res.predicted_price_inr);
    els.resultSentence.textContent = "Your phone's estimated resale value is " + formattedPrice + '.';
    els.resultPrice.textContent = formattedPrice;

    // Price range only if provided by backend response
    var range = res.validation_error_range;
    if (range && range.lower_formatted && range.upper_formatted) {
      els.resultRange.textContent =
        'Typical resale range: ' + range.lower_formatted + ' – ' + range.upper_formatted;
      els.resultRange.hidden = false;
    } else {
      els.resultRange.hidden = true;
    }

    // Phone & Condition Summary
    var p = state.selectedPhone;
    var summaryRows = [
      ['Phone', p.brand + ' ' + p.model],
      ['Variant', formatVariantLabel(p)],
      ['Phone Age', formatAgeLabel(state.ageYears)],
      ['Condition', state.condition],
      ['Screen', state.screenCrack === 'Yes' ? 'Cracked / damaged' : 'No cracks'],
      ['Scratches', state.scratches],
      ['Battery Health', state.batteryUnknown ? 'Typical for age' : state.batteryHealthPct + '%'],
    ];

    if (state.optionalOpen) {
      var extras = [];
      if (state.box) extras.push('Box');
      if (state.charger) extras.push('Charger');
      if (state.invoice) extras.push('Bill');
      if (state.warranty) extras.push('Warranty');
      if (extras.length) {
        summaryRows.push(['Accessories', extras.join(', ')]);
      }
      if (state.repairHistory && state.repairHistory !== 'None') {
        summaryRows.push(['Repair History', state.repairHistory]);
      }
      if (state.city) {
        summaryRows.push(['City', state.city]);
      }
    }

    els.resultSummaryList.innerHTML = '';
    summaryRows.forEach(function (pair) {
      var li = document.createElement('li');
      var label = document.createElement('span');
      label.textContent = pair[0];
      var val = document.createElement('strong');
      val.textContent = pair[1];
      li.appendChild(label);
      li.appendChild(val);
      els.resultSummaryList.appendChild(li);
    });

    // Plain-language factors
    var checkSvg =
      '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"></polyline></svg>';

    els.resultFactorList.innerHTML = '';
    buildPlainLanguageFactors().forEach(function (text) {
      var li = document.createElement('li');
      li.innerHTML = checkSvg;
      var span = document.createElement('span');
      span.textContent = text;
      li.appendChild(span);
      els.resultFactorList.appendChild(li);
    });
  }

  function resetToStart() {
    state.selectedBrand = '';
    state.selectedModel = '';
    state.selectedPhone = null;
    state.brandPhones = [];
    state.models = [];
    state.variants = [];
    state.lastResult = null;

    // Reset Step 2 condition inputs to clean defaults
    state.ageYears = 1.5;
    state.condition = 'Good';
    state.screenCrack = 'No';
    state.scratches = 'Minor';
    state.batteryHealthPct = 85;
    state.batteryUnknown = false;
    state.optionalOpen = false;
    state.box = false;
    state.charger = false;
    state.invoice = false;
    state.warranty = false;
    state.repairHistory = 'None';
    state.city = '';

    syncPillGroupUI(els.agePills, String(state.ageYears));
    syncPillGroupUI(els.conditionGrid, state.condition);
    syncPillGroupUI(els.screenCrackPills, state.screenCrack);
    syncPillGroupUI(els.scratchesPills, state.scratches);
    els.batteryRange.value = String(state.batteryHealthPct);
    els.batteryUnknownCheck.checked = false;
    syncBatteryUI();

    els.optionalToggleBtn.setAttribute('aria-expanded', 'false');
    els.optionalBody.hidden = true;
    els.optBox.checked = false;
    els.optCharger.checked = false;
    els.optInvoice.checked = false;
    els.optWarranty.checked = false;
    els.optRepair.value = 'None';
    els.optCity.value = '';

    els.modelGroup.hidden = true;
    els.variantGroup.hidden = true;
    els.step1SelectedNote.hidden = true;
    renderBrands();
    updateStep1NextState();
    setStep(1);
  }

  /* ===========================
     Event Binding
     =========================== */
  function bindEvents() {
    els.modelSelect.addEventListener('change', function (e) {
      selectModel(e.target.value);
    });

    els.toStep2Btn.addEventListener('click', function () {
      if (!state.selectedPhone) return;
      setStep(2);
    });

    els.changePhoneBtn.addEventListener('click', function () {
      setStep(1);
    });

    els.backToStep1Btn.addEventListener('click', function () {
      setStep(1);
    });

    bindPillGroup(els.agePills, String(state.ageYears), function (val) {
      state.ageYears = Number(val);
    });

    bindPillGroup(els.conditionGrid, state.condition, function (val) {
      state.condition = val;
    });

    bindPillGroup(els.screenCrackPills, state.screenCrack, function (val) {
      state.screenCrack = val;
    });

    bindPillGroup(els.scratchesPills, state.scratches, function (val) {
      state.scratches = val;
    });

    els.batteryRange.addEventListener('input', syncBatteryUI);
    els.batteryUnknownCheck.addEventListener('change', syncBatteryUI);
    syncBatteryUI();

    els.optionalToggleBtn.addEventListener('click', function () {
      state.optionalOpen = !state.optionalOpen;
      els.optionalToggleBtn.setAttribute('aria-expanded', state.optionalOpen ? 'true' : 'false');
      els.optionalBody.hidden = !state.optionalOpen;
    });

    els.optBox.addEventListener('change', function (e) { state.box = e.target.checked; });
    els.optCharger.addEventListener('change', function (e) { state.charger = e.target.checked; });
    els.optInvoice.addEventListener('change', function (e) { state.invoice = e.target.checked; });
    els.optWarranty.addEventListener('change', function (e) { state.warranty = e.target.checked; });
    els.optRepair.addEventListener('change', function (e) { state.repairHistory = e.target.value; });
    els.optCity.addEventListener('change', function (e) { state.city = e.target.value; });

    els.calculateBtn.addEventListener('click', calculateValuation);
    els.checkAnotherBtn.addEventListener('click', resetToStart);
    els.editConditionBtn.addEventListener('click', function () {
      setStep(2);
    });
  }

  function init() {
    cacheElements();
    bindEvents();
    setStep(1);
    loadInitialCatalog();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
