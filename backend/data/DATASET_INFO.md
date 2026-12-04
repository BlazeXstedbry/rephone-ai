# RePhone AI — Dataset Provenance & Governance

## 1. Primary Training Dataset (`backend/data/raw/phones_primary.csv`)

- **Source URL**: `https://huggingface.co/datasets/KumarXAI/used-smartphone-price-3000/resolve/main/used_smartphone_price_dataset_3000.csv`
- **Repository**: `https://huggingface.co/datasets/KumarXAI/used-smartphone-price-3000`
- **Declared License**: Apache-2.0 (as stated on the Hugging Face dataset card)
- **SHA-256**: `7da694425e09423335eb6b0649caefac32ee0717d3fa2551c25f40de50fa8d08`
- **Dimensions**: 3,000 rows × 23 columns (0 duplicate rows)
- **Target Variable**: `estimated_resale_price_inr` (INR, integer, range ₹2,900 – ₹78,800)
- **Baseline Features**: `age_years` (0–5), `storage_gb` (64–512)
- **Important Disclosure**: This dataset consists of **synthetic educational Indian smartphone records**, not verified historical completed marketplace transactions (for example, processors and models are synthetically recombined). All UI screens and API responses explicitly preserve this disclosure.

## 2. Investigated Secondary Lead (`https://github.com/discortx/used-smartphone-price`)

- **Origin**: Mirrors the widely distributed Kaggle "Used Phones & Tablets Pricing Dataset" (ReCell / `ahsan81/used-handheld-device-data`), ~3,454 rows.
- **License**: CC0-1.0 Public Domain (on upstream Kaggle / Hugging Face mirrors).
- **Target Semantics**: `normalized_used_price` — natural-log transformed price in an unspecified non-INR base currency (alongside `normalized_new_price`, `days_used`, `internal_memory`, `ram`, `release_year`, `screen_size`, `4g`, `5g`).
- **Integration Decision**: **DO NOT MERGE** into the Indian INR training dataset. Because `normalized_used_price` is log-transformed and lacks an authoritative currency/exchange-rate provenance, reversing or converting it to INR would introduce fabricated pricing bias. It is supported strictly via an isolated experimental adapter specification in `app/ml/data_loader.py` and kept out of the INR training corpus.

## 3. User-Contributed Completed Sales (`backend/data/user_contributed/sales_template.csv`)

- Provides a strict schema for future verified, properly licensed, non-PII completed-sale records (`final_sale_price_inr`, `price_type`, `data_source`, `source_license`, `is_synthetic`).
- Seller asking prices must not be mixed with completed sale labels.
