# RePhone AI — Scientific ML & FastAPI Backend

## Architecture
- **Analytical Baseline (Model 1)**: `app/ml/scipy_ols.py` using `scipy.linalg.lstsq` on training-only standardized `[1, age_scaled, storage_scaled]` without inverting $X^T X$.
- **Iterative Baseline (Model 2)**: `app/ml/gradient_descent.py` manual NumPy batch Gradient Descent (`lr=0.05`, `iterations=5000`, post-update loss recording, early stopping, stability checks).
- **Advanced Valuation (Model 3)**: `app/ml/train_advanced.py` using Scikit-learn `RandomForestRegressor` (`n_estimators=200`, `min_samples_leaf=2`) inside a `ColumnTransformer` + `Pipeline` evaluated on the exact same 80/20 split (`seed=42`).
- **API**: FastAPI (`app/main.py`) loading persisted artifacts once at startup from `artifacts/`.

## Setup & Training
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/train_all.py
uvicorn app.main:app --reload --port 8000
```

## Testing
```bash
cd backend
.venv/bin/pytest -v
```
