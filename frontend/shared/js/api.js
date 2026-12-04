/**
 * RePhone AI — Scientific API Client
 * Reusable Fetch client connecting standalone HTML screens to FastAPI.
 * Exposes both `window.RePhoneAPI` and `window.api`.
 */
(function (global) {
  var LOCAL_DEV_BASE_URL = 'http://127.0.0.1:8000';
  var DEFAULT_TIMEOUT_MS = 15000;

  function isLocalHostname(hostname) {
    return hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '::1';
  }

  function getDefaultBaseUrl() {
    if (typeof global.location === 'object' && global.location) {
      var protocol = String(global.location.protocol || '');
      var hostname = String(global.location.hostname || '');
      var port = String(global.location.port || '');
      if (protocol === 'http:' || protocol === 'https:') {
        if (isLocalHostname(hostname) && (port === '4173' || port === '4174')) {
          return LOCAL_DEV_BASE_URL;
        }
        return String(global.location.origin || '').replace(/\/+$/, '') || LOCAL_DEV_BASE_URL;
      }
    }
    return LOCAL_DEV_BASE_URL;
  }

  var inrFormatter = new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  });

  var inrDecimalFormatter = new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  function ApiError(message, status, detail) {
    this.name = 'ApiError';
    this.message = message;
    this.status = status || 0;
    this.detail = detail || null;
  }
  ApiError.prototype = Object.create(Error.prototype);
  ApiError.prototype.constructor = ApiError;

  function getBaseUrl() {
    if (typeof global.REPHONE_API_BASE_URL === 'string' && global.REPHONE_API_BASE_URL.trim()) {
      return global.REPHONE_API_BASE_URL.replace(/\/+$/, '');
    }
    var fallback = getDefaultBaseUrl();
    try {
      var stored = global.localStorage && global.localStorage.getItem('rephone_api_base_url');
      if (stored && stored.trim()) {
        var cleanStored = stored.trim().replace(/\/+$/, '');
        var currentHost = (global.location && global.location.hostname) ? String(global.location.hostname) : '';
        var storedPointsLocal = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$/i.test(cleanStored);
        if (!storedPointsLocal || !currentHost || isLocalHostname(currentHost)) {
          return cleanStored;
        }
      }
    } catch (_) {}
    return fallback;
  }

  function setBaseUrl(url) {
    var clean = String(url || getDefaultBaseUrl()).trim().replace(/\/+$/, '');
    global.REPHONE_API_BASE_URL = clean;
    try {
      if (global.localStorage) global.localStorage.setItem('rephone_api_base_url', clean);
    } catch (_) {}
    return clean;
  }

  function buildUrl(path, params) {
    var normalized = path.charAt(0) === '/' ? path : '/' + path;
    var url = new URL(getBaseUrl() + normalized);
    if (params && typeof params === 'object') {
      Object.keys(params).forEach(function (key) {
        var val = params[key];
        if (val !== undefined && val !== null && val !== '') {
          url.searchParams.set(key, String(val));
        }
      });
    }
    return url.toString();
  }

  async function request(path, options) {
    var opts = options || {};
    var timeoutMs = typeof opts.timeoutMs === 'number' ? opts.timeoutMs : DEFAULT_TIMEOUT_MS;
    var controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    var timerId = controller ? setTimeout(function () { controller.abort(); }, timeoutMs) : null;

    var isFormData = typeof FormData !== 'undefined' && opts.body instanceof FormData;
    var headers = Object.assign(
      { Accept: 'application/json' },
      !isFormData && opts.body !== undefined ? { 'Content-Type': 'application/json' } : {},
      opts.headers || {}
    );

    var fetchOpts = {
      method: opts.method || 'GET',
      headers: headers,
      signal: opts.signal || (controller ? controller.signal : undefined),
    };

    if (opts.body !== undefined) {
      fetchOpts.body = isFormData || typeof opts.body === 'string' ? opts.body : JSON.stringify(opts.body);
    }

    var url = buildUrl(path, opts.params);

    try {
      var response = await fetch(url, fetchOpts);
      var contentType = response.headers.get('content-type') || '';
      var data = null;

      if (contentType.indexOf('application/json') !== -1) {
        data = await response.json();
      } else {
        var text = await response.text();
        data = text ? { detail: text } : null;
      }

      if (!response.ok) {
        var detail = (data && (data.detail || data.message)) || response.statusText || 'Request failed';
        if (Array.isArray(detail)) {
          detail = detail.map(function (d) { return d.msg || JSON.stringify(d); }).join('; ');
        }
        throw new ApiError('API error (' + response.status + '): ' + detail, response.status, data);
      }

      return data;
    } catch (err) {
      if (err instanceof ApiError) throw err;
      if (err && err.name === 'AbortError') {
        throw new ApiError('Request timed out after ' + timeoutMs + 'ms (' + url + ')', 408, null);
      }
      throw new ApiError(
        'Cannot reach FastAPI backend at ' + getBaseUrl() + '. Please check the server and retry.',
        0,
        { cause: err ? err.message : String(err) }
      );
    } finally {
      if (timerId) clearTimeout(timerId);
    }
  }

  function get(path, params, options) {
    return request(path, Object.assign({}, options || {}, { method: 'GET', params: params }));
  }

  function post(path, body, options) {
    return request(path, Object.assign({}, options || {}, { method: 'POST', body: body }));
  }

  function upload(path, fileOrFormData, options) {
    var fd;
    if (typeof FormData !== 'undefined' && fileOrFormData instanceof FormData) {
      fd = fileOrFormData;
    } else {
      fd = new FormData();
      fd.append('file', fileOrFormData);
    }
    return request(path, Object.assign({}, options || {}, { method: 'POST', body: fd, timeoutMs: 60000 }));
  }

  function health(options) {
    return get('/api/health', null, options);
  }

  function formatINR(value, decimals) {
    var num = Number(value);
    if (!Number.isFinite(num)) return '—';
    return decimals ? inrDecimalFormatter.format(num) : inrFormatter.format(Math.round(num));
  }

  function classifyError(err) {
    var status = err && typeof err.status === 'number' ? err.status : 0;
    var msg = (err && err.message ? String(err.message) : '').toLowerCase();
    if (status === 0 || status === 408) return 'network_error';
    if (status === 503) {
      if (msg.indexOf('database') !== -1 || msg.indexOf('sqlite') !== -1 || msg.indexOf('db') !== -1) {
        return 'db_unavailable';
      }
      return 'missing_model';
    }
    if (status === 422 || status >= 500) return 'invalid_response';
    return 'invalid_response';
  }

  var client = {
    ApiError: ApiError,
    getBaseUrl: getBaseUrl,
    setBaseUrl: setBaseUrl,
    request: request,
    get: get,
    post: post,
    upload: upload,
    health: health,
    formatINR: formatINR,
    classifyError: classifyError,
  };

  global.RePhoneAPI = client;
  global.api = client;
})(window);
