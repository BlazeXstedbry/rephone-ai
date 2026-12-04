/**
 * RePhone AI — NEXUS Documentation Search, Progress Bar & Mobile Navigation
 */
(function (global) {
  var SEARCH_INDEX = [
    {
      href: '/docs/index.html',
      title: 'Documentation Hub',
      cat: 'Overview',
      text: 'Welcome to RePhone AI NEXUS guides architecture navigation evaluators troubleshooting FAQ glossary want to play.',
    },
    {
      href: '/docs/getting-started.html',
      title: 'Getting Started',
      cat: 'Start Here',
      text: 'Quick start first-time users evaluators run FastAPI uvicorn SQLite static server port 8000 port 4174 health check.',
    },
    {
      href: '/docs/phone-selection.html',
      title: 'Phone Selection & Database Catalogue',
      cat: 'User Guide',
      text: '681 catalog variants 11 brands 38 models 10 regional variants custom phone mode storage RAM chipset consistency SQLite phone_catalog.',
    },
    {
      href: '/docs/price-simulator.html',
      title: 'Price Simulator & Dual Prediction Engine',
      cat: 'User Guide',
      text: 'SciPy OLS scipy.linalg.lstsq NumPy Gradient Descent arithmetic mean 80% validation-error range RandomForest reference Save to DB valuation_history.',
    },
    {
      href: '/docs/understanding-predictions.html',
      title: 'Understanding Your Valuation & Errors',
      cat: 'Interpretation',
      text: 'MAE RMSE R2 0.1900 0.9724 validation error range P10 P90 residual quantiles agreement threshold synthetic dataset honest bounds.',
    },
    {
      href: '/docs/model-laboratory.html',
      title: 'Model Laboratory (OLS vs. Gradient Descent)',
      cat: 'Machine Learning',
      text: 'Closed-form SVD normal equations iterative gradient descent learning rate loss convergence parity plot residual comparison 80/20 split.',
    },
    {
      href: '/docs/explainable-ai.html',
      title: 'Explainable AI (Additive Attribution)',
      cat: 'Machine Learning',
      text: 'b0 intercept age contribution C_age storage contribution C_storage exact waterfall reconstruction error zero RandomForest Gini permutation importance non-causal.',
    },
    {
      href: '/docs/depreciation.html',
      title: 'Depreciation Simulator & Extrapolation',
      cat: 'Tools',
      text: 'Future age trajectory 0 to 5 years supported domain linear slope -4137.70 per year extrapolation warning OLS vs GD curve.',
    },
    {
      href: '/docs/fair-deal.html',
      title: 'Fair Deal Detector',
      cat: 'Tools',
      text: 'Seller asking price audit 7.5% tolerance band below estimated value close to estimated value above estimated value buyer negotiation.',
    },
    {
      href: '/docs/advanced-valuation.html',
      title: 'Advanced 22-Feature RandomForest Studio',
      cat: 'Tools',
      text: 'RandomForestRegressor 22 features launch_price_inr brand processor battery_health_pct condition box 5G defaults MAE 1232 R2 0.9724.',
    },
    {
      href: '/docs/market-intelligence.html',
      title: 'Dataset Intelligence & 8 Analytics Charts',
      cat: 'Data & Charts',
      text: 'Pandas aggregations filters brand storage age condition city scatter plot storage comparison brand median battery health histogram cohort composition.',
    },
    {
      href: '/docs/dataset-explorer.html',
      title: 'Dataset Explorer & SQLite Pagination',
      cat: 'Data & Charts',
      text: '3000 records search sort pagination OLS residual column actual vs predicted error bar chart quality checks.',
    },
    {
      href: '/docs/model-retraining.html',
      title: 'Model Retraining & Safe Promotion Pipeline',
      cat: 'Operations',
      text: 'CSV schema validation candidate training non-destructive isolation atomic joblib promotion training_history model_versions rollback.',
    },
    {
      href: '/docs/mathematical-playground.html',
      title: 'Mathematical Playground & Gradient Descent Math',
      cat: 'Mathematics',
      text: 'Linear regression coefficients intercept cost function J(theta) MSE gradient learning rate alpha iterations convergence divergence unstable learning rate.',
    },
    {
      href: '/docs/data-and-limitations.html',
      title: 'Data Provenance, Ethics & Limitations',
      cat: 'Trust & Limitations',
      text: 'KumarXAI Hugging Face Apache-2.0 synthetic educational dataset non-causal no warranty 2-feature linear underfitting R2 0.19 extrapolation risk.',
    },
    {
      href: '/docs/technical-architecture.html',
      title: 'Technical Architecture & Database Design',
      cat: 'Engineering',
      text: 'FastAPI Pydantic SQLAlchemy Alembic SQLite artifacts joblib standalone HTML NEXUS charts API endpoints directory layout.',
    },
    {
      href: '/docs/evaluator-guide.html',
      title: 'Evaluator & Hackathon Judge Walkthrough',
      cat: 'Reviewers',
      text: '2-minute verification pytest API checks database audit no fake math OLS GD exact agreement RandomForest 0.9724 R2.',
    },
    {
      href: '/docs/provider-settings.html',
      title: 'External Provider Settings Guide',
      cat: 'Integrations',
      text: 'PHONE_SPEC_API_URL PHONE_SPEC_API_KEY VERTEX_SEARCH_PROJECT_ID VERTEX_SEARCH_ENGINE_ID VERTEX_SEARCH_ACCESS_TOKEN EBAY_OAUTH_TOKEN EBAY_MARKETPLACE_ID connected disabled missing credentials rate limited manufacturer specs.',
    },
    {
      href: '/docs/faq.html',
      title: 'Frequently Asked Questions & Troubleshooting',
      cat: 'Support',
      text: 'Troubleshooting missing variant missing RAM missing chipset backend offline port 8000 port 4174 database unavailable empty chart blank page diverged learning rate 503 missing artifact CSV upload external provider R2 0.19 FAQ.',
    },
    {
      href: '/docs/glossary.html',
      title: 'Technical & Mathematical Glossary',
      cat: 'Reference',
      text: 'OLS SVD Gradient Descent Learning Rate Convergence Divergence Cost Function Residual MAE RMSE R2 Feature Scaling Baseline Model Advanced Model Chipset Regional Variant Depreciation Curve Fair Deal Score Explainable AI Synthetic Dataset Data Provenance Data Conflict Missing Value Imputation.',
    },
  ];

  function setupProgress() {
    var bar = document.getElementById('docProgressBar');
    if (!bar) return;
    function update() {
      var doc = document.documentElement;
      var maxScroll = (doc.scrollHeight - doc.clientHeight) || 1;
      var pct = Math.max(0, Math.min(100, (window.scrollY / maxScroll) * 100));
      bar.style.width = pct.toFixed(1) + '%';
    }
    window.addEventListener('scroll', update, { passive: true });
    update();
  }

  function setupMenuToggle() {
    var btn = document.getElementById('docMenuToggle');
    var side = document.getElementById('docSidebar');
    if (!btn || !side) return;
    btn.addEventListener('click', function () {
      side.classList.toggle('is-open');
    });
  }

  function setupSearch() {
    var input = document.getElementById('docSearchInput');
    var results = document.getElementById('docSearchResults');
    if (!input || !results) return;

    function render(query) {
      var q = (query || '').trim().toLowerCase();
      if (!q) {
        results.classList.remove('is-open');
        results.innerHTML = '';
        return;
      }
      var terms = q.split(/\s+/).filter(Boolean);
      var matches = SEARCH_INDEX.map(function (item) {
        var hay = (item.title + ' ' + item.cat + ' ' + item.text).toLowerCase();
        var score = 0;
        terms.forEach(function (t) {
          if (item.title.toLowerCase().indexOf(t) !== -1) score += 4;
          if (hay.indexOf(t) !== -1) score += 1;
        });
        return { item: item, score: score };
      }).filter(function (x) {
        return x.score > 0;
      }).sort(function (a, b) {
        return b.score - a.score;
      }).slice(0, 8);

      if (!matches.length) {
        results.innerHTML = '<div class="doc-search-item"><div class="doc-search-item__title">No matching guides found</div><div class="doc-search-item__snip">Try keywords like OLS, Gradient Descent, troubleshooting, R2, waterfall, or synthetic.</div></div>';
      } else {
        results.innerHTML = matches.map(function (m) {
          return '<a class="doc-search-item" href="' + m.item.href + '">' +
            '<div><span class="doc-search-item__title">' + m.item.title + '</span>' +
            '<span class="doc-search-item__cat">' + m.item.cat + '</span></div>' +
            '<div class="doc-search-item__snip">' + m.item.text.slice(0, 110) + '…</div>' +
            '</a>';
        }).join('');
      }
      results.classList.add('is-open');
    }

    input.addEventListener('input', function () { render(input.value); });
    input.addEventListener('focus', function () { if (input.value.trim()) render(input.value); });
    document.addEventListener('click', function (e) {
      if (!input.contains(e.target) && !results.contains(e.target)) {
        results.classList.remove('is-open');
      }
    });
  }

  function init() {
    setupProgress();
    setupMenuToggle();
    setupSearch();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})(window);
