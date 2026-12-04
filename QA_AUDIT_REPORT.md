# RePhone AI — Complete Engineering & QA Audit Report

**Audit Date:** 2026-12-04  
**Workspace:** `/Users/avyukt/(Demo)Old phone price evaluator`  
**Audit Scope:** Full-stack technical audit across standalone HTML/JS frontend (`11` screens + `20` documentation pages + `index.html`), FastAPI backend (`37` registered routes), SQLite database (`14` tables), ML pipelines (SciPy OLS, NumPy Gradient Descent, Scikit-learn Random Forest), environment/dev scripts, and external provider graceful degradation.

---

## 1. Overall Project Health

**Health Rating:** Healthy / Operational (`VERIFIED` core stack; `FIXED AND VERIFIED` config & audit regression coverage; `PARTIALLY VERIFIED` live third-party provider HTTP flows without credentials and mobile viewport inspections for newly screenshotted pages).

- Both servers are operational: static frontend serving `http://localhost:4174/` and FastAPI backend serving `http://127.0.0.1:8000` (`/api/health` returns `ready: true`, `active_model_version: "v1.0.0"`).
- All **36/36 pytest tests** pass after final edits (`backend/tests/`).
- Protected baseline integrity check (`shasum -a 256 -c backups/pre_design_transformation/protected_sha256.txt`) passes **23/23 OK** (`frontend/model_laboratory_rephone_ai/code.html` and all files under `frontend/docs/` are completely unmodified).

---

## 2. Issues Found

| Severity | Finding | Status |
| :--- | :--- | :--- |
| **Low** | No root `.gitignore` file existed to exclude `.env`, `.venv/`, `__pycache__/`, `.pytest_cache/`, SQLite runtime DB (`backend/data/rephone.db`), or local `backups/` screenshots. | **FIXED AND VERIFIED** |
| **Low** | `start-dev.sh` hardcoded backend port `8000` and frontend port `4173` instead of respecting `REPHONE_API_PORT` / `REPHONE_FRONTEND_PORT` (while live frontend runs on `4174`). | **FIXED AND VERIFIED** |
| **Low** | `backend/.env.example` omitted `REPHONE_FRONTEND_PORT` and documented empty placeholders for optional external API variables (`PHONE_SPEC_API_URL`, `PHONE_SPEC_API_KEY`, `VERTEX_SEARCH_PROJECT_ID`, `VERTEX_SEARCH_ENGINE_ID`, `VERTEX_SEARCH_ACCESS_TOKEN`, `EBAY_OAUTH_TOKEN`, `EBAY_MARKETPLACE_ID`). | **FIXED AND VERIFIED** |
| **Info** | `TestClient` API tests that hit `/api/fair-deal`, `/api/retrain`, or `/api/dataset/validate` write non-destructive history/candidate rows to the configured SQLite database (`valuation_history` 15 → 16, `model_versions` / `training_runs` 20 → 23, `dataset_imports` 15 → 18), while `dataset_records` (`3000`), `phone_catalog` (`681`), and `active_model_version` (`v1.0.0`) remain invariant. | **VERIFIED** (noted for test-isolation awareness) |

Zero critical/high security vulnerabilities, zero hardcoded secrets (`SECRET_SCAN_HITS: 0`), zero missing frontend event handlers, zero missing DOM IDs, and zero broken navigation links (`0/1081`) were found.

---

## 3. Fixes Applied

1. **Created [`.gitignore`](file:///Users/avyukt/%28Demo%29Old%20phone%20price%20evaluator/.gitignore)**
   - Excludes `.env`, `.env.*` (preserving `!.env.example` and `!backend/.env.example`), `backend/.venv/`, `.venv/`, `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.DS_Store`, `.build/`, `.freebuff/`, `backend/data/rephone.db`, `backend/data/user_contributed/`, `backups/`, and `frontend_backup/`.
2. **Updated [`backend/.env.example`](file:///Users/avyukt/%28Demo%29Old%20phone%20price%20evaluator/backend/.env.example)**
   - Added `REPHONE_FRONTEND_PORT=4174` and blank placeholder declarations for `PHONE_SPEC_API_URL`, `PHONE_SPEC_API_KEY`, `VERTEX_SEARCH_PROJECT_ID`, `VERTEX_SEARCH_ENGINE_ID`, `VERTEX_SEARCH_ACCESS_TOKEN`, `EBAY_OAUTH_TOKEN`, and `EBAY_MARKETPLACE_ID=EBAY_IN` with no real credentials.
3. **Updated [`start-dev.sh`](file:///Users/avyukt/%28Demo%29Old%20phone%20price%20evaluator/start-dev.sh)**
   - Parameterized `BACKEND_PORT="${REPHONE_API_PORT:-8000}"` and `FRONTEND_PORT="${REPHONE_FRONTEND_PORT:-4174}"` for port checks, `uvicorn`, `python3 -m http.server`, and startup status messages.
4. **Added [`backend/tests/test_qa_audit_e2e.py`](file:///Users/avyukt/%28Demo%29Old%20phone%20price%20evaluator/backend/tests/test_qa_audit_e2e.py)**
   - Covers `20+` endpoint groups, `404`/`422` validation checks, invalid CSV schema & `normalized_used_price` rejection, non-mutating retraining, OLS vs. Gradient Descent held-out test parity, Random Forest separation, and offline `ProviderStatus.MISSING_CREDENTIALS` behavior across external adapters.

---

## 4. Testing Results (Observed After Final Edits)

| Check Command | Scope | Result |
| :--- | :--- | :--- |
| `bash -n start-dev.sh` | Shell syntax validation on startup script | **PASS** (`SHELL_OK`, exit 0) |
| `backend/.venv/bin/python -m compileall -q backend/app backend/scripts backend/tests` | Python bytecode compilation across app, scripts, and tests | **PASS** (`COMPILEALL_OK`, exit 0) |
| `for f in frontend/shared/js/*.js frontend/docs/docs.js; do node --check "$f" \|\| exit 1; done` | JavaScript syntax check on all shared & docs JS files | **PASS** (`NODE_JS_CHECK_OK`, exit 0) |
| `python3 frontend/validate_navigation.py` | Navigation & link resolver across 11 screens + `index.html` + 20 docs | **PASS** (`11/11` screens, `20/20` docs, `1081` internal references checked, `0` broken links) |
| `PYTHONPATH=backend backend/.venv/bin/pytest backend/tests -v` | Full backend unit, DB, data validation, device intelligence, ML, and API E2E suite (7 test modules) | **PASS** (**36/36 passed**, 0 skipped, 0 failed in 2.95s; 1 upstream Starlette `httpx2` deprecation warning) |
| `shasum -a 256 -c backups/pre_design_transformation/protected_sha256.txt` | Cryptographic hash check on protected UI/docs files | **PASS** (**23/23 OK**) |

---

## 5. API Audit Summary

- **Registered Routes:** `37` FastAPI routes verified via `/openapi.json` (`0` missing from the expected 20-endpoint audit checklist).
- **Live HTTP Verification (`http://127.0.0.1:8000`):**
  - Core `/api/health` and `/api/database/status` verified live after test completion (`ready: true`, `dialect: "sqlite"`, `dataset_records: 3000`, `phone_catalog: 681`).
  - Previously probed **41/41** live HTTP cases (`200` valid, `404` unknown catalog ID `999999`, `422` negative/zero inputs, `200` empty slice `brand=NonExistentBrand`) and verified in automated regression via [`test_qa_audit_e2e.py`](file:///Users/avyukt/%28Demo%29Old%20phone%20price%20evaluator/backend/tests/test_qa_audit_e2e.py).
  - Verified `/api/marketplace/listings` safely returns `available: false`, `listings: []`, and `price_label: "Current asking prices"` when `EBAY_OAUTH_TOKEN` is unset.

---

## 6. Machine Learning Verification

Verified directly against live `/api/models/formulas` and `/api/models/metrics` (`80/20` train/test split over the 3,000-row INR dataset):

- **SciPy OLS (`scipy.linalg.lstsq`):**
  - Equation: `P = 30,898.00 - 4,137.70 × Age - 0.32 × Storage`
  - Held-out Test (`600` rows): `MAE = 9024.4296`, `RMSE = 10889.1926`, `R² = 0.190007`, `MedAE = 8130.822`
  - Deploy fit time: `0.0829 ms`, numerical rank `3`, condition number `1.001529`
- **NumPy Vectorized Gradient Descent:**
  - Equation: `P = 30,897.91 - 4,137.66 × Age - 0.32 × Storage`
  - Held-out Test (`600` rows): `MAE = 9024.4289`, `RMSE = 10889.1908`, `R² = 0.190008`, `MedAE = 8130.859`
  - Converged parity with OLS (`|OLS_test_RMSE - GD_test_RMSE| < 1.0`, `|ΔR²| < 1e-4`, max held-out prediction diff `₹0.1031`).
- **Scikit-learn Random Forest (Advanced Multi-Feature Valuation):**
  - Held-out Test: `MAE = 1231.7112`, `RMSE = 2011.0048`, `R² = 0.972374`, `MedAE = 694.8509`
  - Strictly separated from the 2-feature OLS/GD baseline pipeline.

---

## 7. Configuration & Security Audit

- **CORS Policy:** Configured in [`backend/app/config.py`](file:///Users/avyukt/%28Demo%29Old%20phone%20price%20evaluator/backend/app/config.py) & [`backend/app/main.py`](file:///Users/avyukt/%28Demo%29Old%20phone%20price%20evaluator/backend/app/main.py) with `allow_credentials=False` and explicit localhost/127.0.0.1 origins (`4173`, `4174`).
- **Secret Scan:** Full workspace scan returned `0` hardcoded API keys, tokens, or private secrets.
- **Validation & Safety Guards:**
  - `validate_and_clean_dataframe` blocks `normalized_used_price` / `log_price` external target schemas unless INR price columns exist, enforces INR bounds and physical condition allowlists, and refuses candidate overwriting on invalid CSVs (`422` on `/api/retrain`).
  - `/api/math/experiment` explicitly sets `production_model_modified: false` and leaves production artifacts untouched.

---

## 8. Remaining Issues / Partial Verifications

- **Live External API Calls (`BLOCKED` / Offline Fallback Verified):** `PhoneSpecAPIProvider`, `WebSearchSpecProvider`, and `EbayBrowseMarketplaceProvider` require user-supplied environment credentials (`PHONE_SPEC_API_KEY`, `VERTEX_SEARCH_*`, `EBAY_OAUTH_TOKEN`). Live authenticated external HTTP calls were not executed; only unauthenticated `ProviderStatus.MISSING_CREDENTIALS` fallback was verified.
- **Visual Viewport Scope (`PARTIALLY VERIFIED` on Mobile):** Desktop screenshots (`1440x900.png`) for `depreciation_simulator_rephone_ai`, `dataset_explorer_rephone_ai`, `model_retraining_rephone_ai`, `mathematical_playground_rephone_ai`, and `model_laboratory_rephone_ai` were captured (`backups/qa_audit_shots/`) and inspected directly, confirming live API population and zero visual breakage. Companion `390x844.png` mobile captures were generated on disk for those 5 pages but not individually inspected via image read.
- **Version Control:** Workspace is not initialized as a Git repository (`NOT_A_GIT_REPO`); `.gitignore` is in place for future Git initialization.

---

## 9. Final Verification Tags

- Backend API, DB & Data Integrity (`37` routes, `14` SQLite tables, `3,000` CSV/DB records, `681` catalog entries): **`VERIFIED`**
- ML Models (SciPy OLS, NumPy GD parity, Scikit-learn Random Forest, non-mutating retrain & playground): **`VERIFIED`**
- Frontend Navigation, Syntax & Protected Baseline (`11/11` screens, `20/20` docs, `23/23` SHA-256 protected hashes, `1440x900` visual inspection of remaining 5 pages): **`VERIFIED`**
- Dev Configuration, `.gitignore`, `.env.example`, `start-dev.sh`, and Audit E2E Regression Suite (`36/36` pytest passing): **`FIXED AND VERIFIED`**
- External Live API Adapters without configured credentials & uninspected `390x844` mobile screenshots: **`PARTIALLY VERIFIED`**
