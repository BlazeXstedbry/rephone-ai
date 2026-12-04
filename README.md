# RePhone AI — NEXUS Full-Stack Scientific Smartphone Valuation Platform

RePhone AI combines the standalone 11-screen **NEXUS Luxury** static HTML/CSS/JS frontend (`frontend/`) with a real Python **SciPy + NumPy + Pandas + Scikit-learn + FastAPI** machine learning backend (`backend/`).

## Architecture
- **Frontend (`frontend/`)**: 11 standalone HTML screens, shared NEXUS multi-morph CSS & Canvas 2D engines (`design-tokens.css`, `nexus-effects.css`, `currency-rain.js`, `particle-engine.js`, `pointer-effects.js`, `device-environment.js`), and Fetch API connectors (`api.js`, `nexus-backend.js`). Zero hardcoded JS prediction formulas.
- **Backend (`backend/`)**:
  - `scipy.linalg.lstsq` analytical Ordinary Least Squares (`age_years`, `storage_gb` → INR)
  - Manual NumPy Gradient Descent (identical train/test split & training-only standardization)
  - Scikit-learn `RandomForestRegressor` advanced 22-feature pipeline
  - Pandas Dataset Market Insights, empirical validation-error residual quantiles, exact linear additive explainability, Fair Deal Detector, saved-model Depreciation curves, isolated Mathematical Playground experiments, and CSV-based candidate retraining with atomic promotion.

## Dataset Provenance & Disclosure
- **Primary Dataset**: `backend/data/raw/phones_primary.csv` downloaded from Hugging Face (`KumarXAI/used-smartphone-price-3000`, **Apache-2.0**, 3,000 rows × 23 columns, SHA-256 `7da694425e09423335eb6b0649caefac32ee0717d3fa2551c25f40de50fa8d08`).
- **Disclosure**: Records are **synthetic educational Indian smartphone data**, not verified completed marketplace sales.
- **Secondary Lead (`discortx/used-smartphone-price`)**: Investigated and intentionally **not merged** because `normalized_used_price` is log-transformed in an unspecified non-INR currency.

## Quick Start

### Option 1: Combined Development Launcher
```bash
chmod +x start-dev.sh
./start-dev.sh
```

### Option 2: Manual Startup
**Backend:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/download_dataset.py
python scripts/import_dataset.py
python scripts/train_all.py
uvicorn app.main:app --reload --port 8000
```

**Frontend (from project root):**
```bash
python3 -m http.server 4173 --directory frontend
```

## URLs
- **Frontend**: `http://localhost:4173/` (or `http://localhost:4174/` if 4173 is already occupied)
- **FastAPI Backend**: `http://127.0.0.1:8000/`
- **Interactive Swagger Docs**: `http://127.0.0.1:8000/docs`

## API Endpoints
- `GET /api/health`
- `GET /api/dataset/summary`, `GET /api/dataset/columns`, `GET /api/dataset/rows`, `POST /api/dataset/validate`
- `GET /api/models/metrics`, `GET /api/models/formulas`, `GET /api/models/diagnostics`
- `POST /api/predict/basic`, `POST /api/predict/advanced`
- `GET /api/market/insights`
- `POST /api/depreciation`, `POST /api/fair-deal`, `POST /api/math/experiment`
- `POST /api/retrain`, `POST /api/retrain/promote`, `GET /api/training/history`
