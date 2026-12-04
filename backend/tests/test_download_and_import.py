"""Tests for streaming CSV downloader, SHA-256 verification, DB rollback, unique constraints, and import history."""

from __future__ import annotations

from pathlib import Path
import urllib.error

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError

from app.config import PRIMARY_RAW_CSV
from app.db.models import DatasetRecord, DatasetSource
from app.db.session import SessionLocal
from app.main import app
from app.services.dataset_download import compute_file_sha256, download_csv_atomic, verify_csv_file


def test_downloader_skips_existing_valid_file_and_computes_sha256() -> None:
    meta = download_csv_atomic(dest_path=PRIMARY_RAW_CSV, force=False, write_metadata=False)
    assert meta["downloaded_this_run"] is False
    assert meta["row_count"] == 3000
    assert meta["column_count"] == 23
    assert meta["sha256"] == compute_file_sha256(PRIMARY_RAW_CSV)


def test_downloader_handles_failed_request_without_corrupting_destination(tmp_path: Path, monkeypatch) -> None:
    dest = tmp_path / "phones.csv"
    dest.write_text("age_years,storage_gb,estimated_resale_price_inr\n1,128,25000\n", encoding="utf-8")
    original_sha = compute_file_sha256(dest)

    def _fail_urlopen(*_args, **_kwargs):
        raise urllib.error.URLError("simulated network error")

    monkeypatch.setattr("urllib.request.urlopen", _fail_urlopen)

    with pytest.raises(urllib.error.URLError):
        download_csv_atomic(url="https://example.invalid/phones.csv", dest_path=dest, force=True, write_metadata=False)

    assert dest.is_file()
    assert compute_file_sha256(dest) == original_sha
    assert not dest.with_suffix(".csv.part").exists()


def test_verify_csv_rejects_invalid_or_missing_columns(tmp_path: Path) -> None:
    bad = tmp_path / "invalid.csv"
    bad.write_text("foo,bar\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing required baseline columns"):
        verify_csv_file(bad)


def test_unique_constraint_and_transaction_rollback() -> None:
    with SessionLocal() as db:
        source = db.query(DatasetSource).first()
        assert source is not None
        dup = DatasetRecord(
            source_id=source.id,
            source_row_id=1,  # already exists for source_id=1
            age_years=2.0,
            storage_gb=128.0,
            estimated_resale_price_inr=20000.0,
            is_synthetic=True,
        )
        db.add(dup)
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()
        # Verify count remains intact after rollback
        assert db.query(DatasetRecord).filter_by(source_id=source.id).count() == 3000


def test_import_history_endpoint_and_catalog_provenance_flags() -> None:
    with TestClient(app) as client:
        hist = client.get("/api/dataset/import-history")
        assert hist.status_code == 200
        body = hist.json()
        assert body["total"] >= 1
        assert any(imp["rows_valid"] == 3000 for imp in body["imports"])

        phones = client.get("/api/phones/search", params={"page": 1, "page_size": 5}).json()["phones"]
        assert len(phones) == 5
        assert phones[0]["is_synthetic"] is True
        assert phones[0]["is_verified_catalog_entry"] is True
        assert phones[0]["verification_status"] == "verified"
