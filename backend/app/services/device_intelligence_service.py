"""Device Intelligence, Data Coverage Audit, Provenance Logging, and Priority Spec Enrichment."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import QUALITY_REPORT_PATH
from app.db.models import (
    DataConflict,
    DatasetImport,
    DatasetRecord,
    DatasetSource,
    DataSource,
    PhoneCatalog,
    PhoneVariant,
    SpecificationEnrichmentLog,
)
from app.db.session import SessionLocal, engine
from app.integrations.base_provider import SpecEnrichmentCandidate
from app.integrations.manufacturer_provider import ManufacturerSpecProvider
from app.integrations.phone_spec_provider import PhoneSpecAPIProvider
from app.integrations.web_search_provider import WebSearchSpecProvider
from app.ml.model_registry import registry


IMPORTANT_FIELDS: list[tuple[str, str, str]] = [
    # (field_name, table_source: dataset_records|phone_catalog, classification: required_baseline|optional_advanced|catalog_enriched)
    ("brand", "dataset_records", "optional_advanced"),
    ("model", "dataset_records", "optional_advanced"),
    ("storage_gb", "dataset_records", "required_baseline"),
    ("ram_gb", "dataset_records", "optional_advanced"),
    ("processor", "dataset_records", "optional_advanced"),
    ("chipset_manufacturer", "phone_catalog", "catalog_enriched"),
    ("chipset_name", "phone_catalog", "catalog_enriched"),
    ("regional_variant", "phone_catalog", "catalog_enriched"),
    ("battery_capacity_mah", "phone_catalog", "catalog_enriched"),
    ("launch_year", "dataset_records", "optional_advanced"),
    ("launch_price_inr", "dataset_records", "optional_advanced"),
    ("display_hz", "dataset_records", "optional_advanced"),
    ("camera_mp", "dataset_records", "optional_advanced"),
    ("battery_health_pct", "dataset_records", "optional_advanced"),
    ("condition", "dataset_records", "optional_advanced"),
    ("age_years", "dataset_records", "required_baseline"),
    ("estimated_resale_price_inr", "dataset_records", "required_baseline"),
]


def _normalize_key(value: str | None) -> str:
    return " ".join(str(value or "").strip().lower().split())


def ensure_registered_providers(db: Session) -> list[dict[str, Any]]:
    """Sync modular provider metadata rows into the data_sources SQLite/PostgreSQL table."""
    providers = [
        ManufacturerSpecProvider().metadata(),
        PhoneSpecAPIProvider().metadata(),
        WebSearchSpecProvider().metadata(),
    ]
    for meta in providers:
        existing = db.scalar(select(DataSource).where(DataSource.name == meta.provider_name))
        if existing is None:
            db.add(
                DataSource(
                    name=meta.provider_name,
                    provider_type=f"priority_{meta.priority}",
                    source_url=meta.source_url,
                    license_reference=meta.license_reference,
                    auth_required=meta.auth_required,
                    rate_limit_rpm=meta.rate_limit_rpm,
                    reliability_score=meta.reliability_score,
                    is_active=meta.configured,
                )
            )
        else:
            existing.source_url = meta.source_url
            existing.license_reference = meta.license_reference
            existing.auth_required = meta.auth_required
            existing.rate_limit_rpm = meta.rate_limit_rpm
            existing.reliability_score = meta.reliability_score
            existing.is_active = meta.configured
    db.flush()
    return [m.to_dict() for m in providers]


def _serialize_spec(p: PhoneCatalog, db: Session | None = None) -> dict[str, Any]:
    checked_fields = [
        p.brand,
        p.model,
        p.regional_variant,
        p.storage_gb,
        p.ram_gb,
        p.chipset_manufacturer,
        p.chipset_family,
        p.chipset_name,
        p.launch_year,
        p.launch_price_inr,
        p.display_hz,
        p.camera_mp,
        p.battery_capacity_mah,
    ]
    present = sum(1 for v in checked_fields if v is not None and str(v).strip() != "")
    completeness_pct = round((present / len(checked_fields)) * 100.0, 1)

    logs: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    if db is not None:
        log_rows = db.scalars(
            select(SpecificationEnrichmentLog)
            .where(SpecificationEnrichmentLog.phone_catalog_id == p.id)
            .order_by(SpecificationEnrichmentLog.id.desc())
            .limit(10)
        ).all()
        logs = [
            {
                "field_name": lr.field_name,
                "original_value": lr.original_value,
                "enriched_value": lr.enriched_value,
                "source_name": lr.source_name,
                "source_url": lr.source_url,
                "verification_status": lr.verification_status,
                "confidence": lr.confidence,
                "regional_variant": lr.regional_variant,
                "review_status": lr.review_status,
                "retrieved_at": lr.retrieved_at.isoformat() if lr.retrieved_at else None,
            }
            for lr in log_rows
        ]
        conflict_rows = db.scalars(
            select(DataConflict)
            .where(DataConflict.phone_catalog_id == p.id)
            .order_by(DataConflict.id.desc())
        ).all()
        conflicts = [
            {
                "id": cr.id,
                "field_name": cr.field_name,
                "existing_value": cr.existing_value,
                "incoming_value": cr.incoming_value,
                "existing_source": cr.existing_source,
                "incoming_source": cr.incoming_source,
                "incoming_source_url": cr.incoming_source_url,
                "existing_confidence": cr.existing_confidence,
                "incoming_confidence": cr.incoming_confidence,
                "regional_variant": cr.regional_variant,
                "review_status": cr.review_status,
            }
            for cr in conflict_rows
        ]

    return {
        "id": p.id,
        "brand": p.brand,
        "normalized_brand": p.normalized_brand,
        "model": p.model,
        "normalized_model": p.normalized_model,
        "regional_variant": p.regional_variant,
        "display_name": f"{p.brand} {p.model} · {p.regional_variant} ({p.ram_gb}GB / {p.storage_gb}GB)",
        "storage_gb": p.storage_gb,
        "ram_gb": p.ram_gb,
        "chipset_manufacturer": p.chipset_manufacturer,
        "chipset_family": p.chipset_family,
        "chipset_name": p.chipset_name,
        "chipset_status": (
            "verified"
            if p.chipset_name and p.verification_status == "verified"
            else ("unavailable" if not p.chipset_name else p.verification_status)
        ),
        "processor": p.chipset_name or p.processor,
        "raw_csv_processor_mode": p.processor,
        "launch_year": p.launch_year,
        "launch_price_inr": p.launch_price_inr,
        "display_hz": p.display_hz,
        "camera_mp": p.camera_mp,
        "battery_capacity_mah": p.battery_capacity_mah,
        "data_source": p.source_url or "Primary Educational CSV (synthetic)",
        "source_url": p.source_url,
        "source_id": p.source_id,
        "source_record_id": p.source_record_id,
        "verification_status": p.verification_status,
        "data_confidence": p.data_confidence,
        "is_verified_catalog_entry": bool(p.is_verified_catalog_entry),
        "is_synthetic": bool(p.is_synthetic),
        "completeness_pct": completeness_pct,
        "last_verified_at": p.last_verified_at.isoformat() if p.last_verified_at else None,
        "enrichment_logs": logs,
        "conflicts": conflicts,
        "has_conflicts": len(conflicts) > 0,
    }


def get_phone_specifications(phone_id: int) -> dict[str, Any] | None:
    with SessionLocal() as db:
        p = db.get(PhoneCatalog, phone_id)
        if p is None:
            return None
        return _serialize_spec(p, db=db)


def get_phone_variants(phone_id: int) -> dict[str, Any] | None:
    with SessionLocal() as db:
        p = db.get(PhoneCatalog, phone_id)
        if p is None:
            return None
        variants = db.scalars(
            select(PhoneCatalog)
            .where(
                PhoneCatalog.normalized_brand == p.normalized_brand,
                PhoneCatalog.normalized_model == p.normalized_model,
            )
            .order_by(
                PhoneCatalog.regional_variant.asc(),
                PhoneCatalog.storage_gb.asc(),
                PhoneCatalog.ram_gb.asc(),
            )
        ).all()
        regional_variants = sorted({v.regional_variant for v in variants if v.regional_variant})
        return {
            "brand": p.brand,
            "model": p.model,
            "regional_variants": regional_variants,
            "variant_count": len(variants),
            "variants": [_serialize_spec(v, db=db) for v in variants],
        }


def list_supported_chipsets(
    brand: str | None = None,
    model: str | None = None,
    regional_variant: str | None = None,
) -> dict[str, Any]:
    """Return ONLY chipsets verified/recorded for the requested brand/model/variant."""
    with SessionLocal() as db:
        stmt = select(PhoneCatalog)
        if brand and brand.lower() != "all":
            stmt = stmt.where(PhoneCatalog.normalized_brand == _normalize_key(brand))
        if model and model.lower() != "all":
            stmt = stmt.where(PhoneCatalog.normalized_model == _normalize_key(model))
        if regional_variant and regional_variant.lower() != "all":
            stmt = stmt.where(PhoneCatalog.regional_variant == regional_variant)
        rows = db.scalars(stmt).all()

    seen: set[tuple[str | None, str | None, str | None, str]] = set()
    chipsets: list[dict[str, Any]] = []
    for r in rows:
        cname = r.chipset_name
        if not cname:
            continue
        key = (r.chipset_manufacturer, r.chipset_family, cname, r.regional_variant)
        if key in seen:
            continue
        seen.add(key)
        chipsets.append(
            {
                "chipset_manufacturer": r.chipset_manufacturer,
                "chipset_family": r.chipset_family,
                "chipset_name": cname,
                "regional_variant": r.regional_variant,
                "verification_status": r.verification_status,
                "data_confidence": r.data_confidence,
            }
        )
    return {
        "brand": brand,
        "model": model,
        "regional_variant": regional_variant,
        "count": len(chipsets),
        "chipsets": chipsets,
    }


def _apply_candidate_to_entry(
    db: Session,
    entry: PhoneCatalog,
    cand: SpecEnrichmentCandidate,
    now: datetime,
) -> tuple[bool, int]:
    """
    Apply enriched fields safely without overwriting higher-confidence verified records.
    Returns (enriched_any_field, new_conflict_count).
    """
    enriched = False
    conflicts_added = 0

    if cand.confidence < entry.data_confidence and entry.verification_status == "verified":
        # Respect provenance hierarchy: never let a lower-confidence source overwrite a verified value.
        if cand.chipset_name and entry.chipset_name and cand.chipset_name.lower() != entry.chipset_name.lower():
            db.add(
                DataConflict(
                    phone_catalog_id=entry.id,
                    field_name="chipset_name",
                    existing_value=entry.chipset_name,
                    incoming_value=cand.chipset_name,
                    existing_source=entry.source_url or "Verified Catalogue",
                    incoming_source=cand.source_name,
                    incoming_source_url=cand.source_url,
                    existing_confidence=entry.data_confidence,
                    incoming_confidence=cand.confidence,
                    regional_variant=entry.regional_variant,
                    review_status="pending_review",
                )
            )
            conflicts_added += 1
        return False, conflicts_added

    # Detect conflict between original synthetic CSV processor and verified manufacturer chipset
    if (
        cand.chipset_name
        and entry.processor
        and entry.processor.strip().lower() != cand.chipset_name.strip().lower()
    ):
        existing_conflict = db.scalar(
            select(DataConflict).where(
                DataConflict.phone_catalog_id == entry.id,
                DataConflict.field_name == "processor_vs_chipset_name",
                DataConflict.incoming_value == cand.chipset_name,
            )
        )
        if existing_conflict is None:
            db.add(
                DataConflict(
                    phone_catalog_id=entry.id,
                    field_name="processor_vs_chipset_name",
                    existing_value=entry.processor,
                    incoming_value=cand.chipset_name,
                    existing_source="Primary Synthetic CSV Mode (KumarXAI Apache-2.0)",
                    incoming_source=cand.source_name,
                    incoming_source_url=cand.source_url,
                    existing_confidence=0.30,
                    incoming_confidence=cand.confidence,
                    regional_variant=cand.regional_variant,
                    review_status="resolved_prefer_official_oem",
                )
            )
            conflicts_added += 1

    fields_to_update: list[tuple[str, Any]] = [
        ("chipset_manufacturer", cand.chipset_manufacturer),
        ("chipset_family", cand.chipset_family),
        ("chipset_name", cand.chipset_name),
        ("battery_capacity_mah", cand.battery_capacity_mah),
    ]
    for fname, new_val in fields_to_update:
        if new_val is None:
            continue
        old_val = getattr(entry, fname)
        if str(old_val or "") == str(new_val):
            continue
        setattr(entry, fname, new_val)
        db.add(
            SpecificationEnrichmentLog(
                phone_catalog_id=entry.id,
                field_name=fname,
                original_value=None if old_val is None else str(old_val),
                enriched_value=str(new_val),
                source_name=cand.source_name,
                source_url=cand.source_url,
                retrieved_at=now,
                verification_status=cand.verification_status,
                confidence=cand.confidence,
                regional_variant=entry.regional_variant,
                review_status="approved" if cand.verification_status == "verified" else "pending_review",
            )
        )
        enriched = True

    if enriched or entry.verification_status != cand.verification_status:
        entry.verification_status = cand.verification_status
        entry.data_confidence = cand.confidence
        entry.source_url = cand.source_url
        entry.is_verified_catalog_entry = cand.verification_status == "verified"
        entry.last_verified_at = now
        if cand.chipset_name and cand.verification_status == "verified":
            # Keep original raw CSV processor in catalog_metadata while updating verified processor display
            meta = dict(entry.catalog_metadata or {})
            if entry.processor and "raw_csv_processor_mode" not in meta:
                meta["raw_csv_processor_mode"] = entry.processor
            meta["chipset_enrichment_source"] = cand.source_name
            entry.catalog_metadata = meta
            entry.processor = cand.chipset_name

    # Sync PhoneVariant row
    pv = db.scalar(
        select(PhoneVariant).where(
            PhoneVariant.phone_catalog_id == entry.id,
            PhoneVariant.regional_variant == entry.regional_variant,
            PhoneVariant.storage_gb == entry.storage_gb,
            PhoneVariant.ram_gb == entry.ram_gb,
        )
    )
    if pv is None:
        db.add(
            PhoneVariant(
                phone_catalog_id=entry.id,
                brand=entry.brand,
                model=entry.model,
                regional_variant=entry.regional_variant,
                storage_gb=entry.storage_gb,
                ram_gb=entry.ram_gb,
                chipset_manufacturer=entry.chipset_manufacturer,
                chipset_family=entry.chipset_family,
                chipset_name=entry.chipset_name,
                battery_capacity_mah=entry.battery_capacity_mah,
                verification_status=entry.verification_status,
                data_confidence=entry.data_confidence,
            )
        )
    else:
        pv.chipset_manufacturer = entry.chipset_manufacturer
        pv.chipset_family = entry.chipset_family
        pv.chipset_name = entry.chipset_name
        pv.battery_capacity_mah = entry.battery_capacity_mah
        pv.verification_status = entry.verification_status
        pv.data_confidence = entry.data_confidence

    return enriched, conflicts_added


def sync_and_enrich_database(force: bool = False) -> dict[str, Any]:
    """
    Populate normalized fields, legitimate regional variants, verified OEM chipsets,
    and audit logs/conflicts across the entire SQLite phone_catalog.
    """
    mfr = ManufacturerSpecProvider()
    spec_api = PhoneSpecAPIProvider()
    web_search = WebSearchSpecProvider()
    now = datetime.now(timezone.utc)

    with SessionLocal() as db:
        ensure_registered_providers(db)
        entries = db.scalars(select(PhoneCatalog).order_by(PhoneCatalog.id.asc())).all()

        # Pass 1: Backfill normalized_brand / normalized_model and clone legitimate regional variants
        existing_keys: set[tuple[int, str, str, str, int, int]] = set()
        for p in entries:
            if not p.normalized_brand:
                p.normalized_brand = _normalize_key(p.brand)
            if not p.normalized_model:
                p.normalized_model = _normalize_key(p.model)
            if not p.regional_variant:
                p.regional_variant = "Global / India"
            existing_keys.add(
                (p.source_id, p.normalized_brand, p.normalized_model, p.regional_variant, p.storage_gb, p.ram_gb)
            )

        db.flush()

        # Group base variants by (source_id, normalized_brand, normalized_model, storage_gb, ram_gb)
        created_regional_variants = 0
        for p in list(entries):
            candidates = mfr.lookup_variants(p.brand, p.model)
            if not candidates:
                continue
            primary_cand = candidates[0]
            if p.regional_variant == "Global / India" and primary_cand.regional_variant != "Global / India":
                new_key = (
                    p.source_id,
                    p.normalized_brand,
                    p.normalized_model,
                    primary_cand.regional_variant,
                    p.storage_gb,
                    p.ram_gb,
                )
                if new_key not in existing_keys:
                    existing_keys.discard(
                        (p.source_id, p.normalized_brand, p.normalized_model, p.regional_variant, p.storage_gb, p.ram_gb)
                    )
                    p.regional_variant = primary_cand.regional_variant
                    existing_keys.add(new_key)

            for extra_cand in candidates[1:]:
                extra_key = (
                    p.source_id,
                    p.normalized_brand,
                    p.normalized_model,
                    extra_cand.regional_variant,
                    p.storage_gb,
                    p.ram_gb,
                )
                if extra_key not in existing_keys:
                    clone = PhoneCatalog(
                        brand=p.brand,
                        normalized_brand=p.normalized_brand,
                        model=p.model,
                        normalized_model=p.normalized_model,
                        regional_variant=extra_cand.regional_variant,
                        storage_gb=p.storage_gb,
                        ram_gb=p.ram_gb,
                        processor=p.processor,
                        launch_year=p.launch_year,
                        launch_price_inr=p.launch_price_inr,
                        display_hz=p.display_hz,
                        camera_mp=p.camera_mp,
                        sample_count=p.sample_count,
                        source_id=p.source_id,
                        source_record_id=p.source_record_id,
                        verification_status="pending_verification",
                        data_confidence=0.5,
                        is_verified_catalog_entry=False,
                        is_synthetic=p.is_synthetic,
                        catalog_metadata=dict(p.catalog_metadata or {}),
                    )
                    db.add(clone)
                    existing_keys.add(extra_key)
                    created_regional_variants += 1

        db.flush()

        # Pass 2: Enrich all rows in priority order: DB -> Official OEM -> Licensed API -> Web Search
        all_rows = db.scalars(select(PhoneCatalog).order_by(PhoneCatalog.id.asc())).all()
        eligible_count = 0
        enriched_count = 0
        unresolved_count = 0
        conflicts_logged = 0

        for row in all_rows:
            needs_enrichment = force or not row.chipset_name or not row.battery_capacity_mah
            if needs_enrichment:
                eligible_count += 1

            cands = mfr.lookup_variants(row.brand, row.model)
            chosen: SpecEnrichmentCandidate | None = None
            if cands:
                chosen = next(
                    (c for c in cands if c.regional_variant == row.regional_variant),
                    cands[0],
                )
            elif spec_api.is_configured:
                api_cands = spec_api.lookup_variants(row.brand, row.model)
                chosen = api_cands[0] if api_cands else None
            elif web_search.is_configured:
                ws_cands = web_search.lookup_variants(row.brand, row.model)
                chosen = ws_cands[0] if ws_cands else None

            if chosen is not None:
                did_enrich, new_conflicts = _apply_candidate_to_entry(db, row, chosen, now)
                if did_enrich:
                    enriched_count += 1
                conflicts_logged += new_conflicts
            else:
                if not row.chipset_name:
                    row.verification_status = "unavailable"
                    unresolved_count += 1

        db.commit()

        total_catalog = int(db.scalar(select(func.count(PhoneCatalog.id))) or 0)
        total_logs = int(db.scalar(select(func.count(SpecificationEnrichmentLog.id))) or 0)
        total_conflicts = int(db.scalar(select(func.count(DataConflict.id))) or 0)

    return {
        "eligible_for_enrichment": eligible_count,
        "successfully_enriched": enriched_count,
        "created_regional_variants": created_regional_variants,
        "unresolved": unresolved_count,
        "conflicts_detected": conflicts_logged,
        "total_catalog_variants": total_catalog,
        "total_enrichment_logs": total_logs,
        "total_data_conflicts": total_conflicts,
    }


def compute_data_coverage_report() -> dict[str, Any]:
    """Audit dataset_records & phone_catalog completeness, uniqueness by brand/model, and enrichment health."""
    with SessionLocal() as db:
        total_records = int(db.scalar(select(func.count(DatasetRecord.id))) or 0)
        total_catalog = int(db.scalar(select(func.count(PhoneCatalog.id))) or 0)

        field_stats: list[dict[str, Any]] = []
        for field_name, table_name, classification in IMPORTANT_FIELDS:
            if table_name == "dataset_records":
                col = getattr(DatasetRecord, field_name)
                total = total_records
                present = int(
                    db.scalar(
                        select(func.count(DatasetRecord.id)).where(col.is_not(None))
                    )
                    or 0
                )
                unique_vals = int(db.scalar(select(func.count(func.distinct(col))).where(col.is_not(None))) or 0)
                unique_by_brand = db.execute(
                    select(DatasetRecord.brand, func.count(func.distinct(col)))
                    .where(col.is_not(None))
                    .group_by(DatasetRecord.brand)
                    .order_by(DatasetRecord.brand)
                ).all()
                unique_by_model_count = int(
                    db.scalar(
                        select(func.count()).select_from(
                            select(DatasetRecord.brand, DatasetRecord.model, col)
                            .where(col.is_not(None))
                            .distinct()
                            .subquery()
                        )
                    )
                    or 0
                )
            else:
                col = getattr(PhoneCatalog, field_name)
                total = total_catalog
                present = int(db.scalar(select(func.count(PhoneCatalog.id)).where(col.is_not(None))) or 0)
                unique_vals = int(db.scalar(select(func.count(func.distinct(col))).where(col.is_not(None))) or 0)
                unique_by_brand = db.execute(
                    select(PhoneCatalog.brand, func.count(func.distinct(col)))
                    .where(col.is_not(None))
                    .group_by(PhoneCatalog.brand)
                    .order_by(PhoneCatalog.brand)
                ).all()
                unique_by_model_count = int(
                    db.scalar(
                        select(func.count()).select_from(
                            select(PhoneCatalog.brand, PhoneCatalog.model, col)
                            .where(col.is_not(None))
                            .distinct()
                            .subquery()
                        )
                    )
                    or 0
                )

            missing = max(0, total - present)
            pct = round((present / total) * 100.0, 2) if total > 0 else 0.0
            reliable_for_training = (
                table_name == "dataset_records" and pct >= 80.0 and unique_vals > 1
            )
            field_stats.append(
                {
                    "field": field_name,
                    "table": table_name,
                    "classification": classification,
                    "total_records": total,
                    "present_values": present,
                    "missing_values": missing,
                    "completeness_pct": pct,
                    "unique_values": unique_vals,
                    "unique_by_brand": {str(b): int(cnt) for b, cnt in unique_by_brand if b},
                    "unique_model_attribute_pairs": unique_by_model_count,
                    "reliable_for_training": reliable_for_training,
                }
            )

        # Aggregate key KPIs for Dataset Explorer Coverage UI
        def _pct(fname: str) -> float:
            match = next((f for f in field_stats if f["field"] == fname), None)
            return match["completeness_pct"] if match else 0.0

        brand_count = int(db.scalar(select(func.count(func.distinct(PhoneCatalog.brand)))) or 0)
        model_count = int(db.scalar(select(func.count(func.distinct(PhoneCatalog.model)))) or 0)
        regional_variant_count = int(db.scalar(select(func.count(func.distinct(PhoneCatalog.regional_variant)))) or 0)
        verified_catalog_count = int(
            db.scalar(select(func.count(PhoneCatalog.id)).where(PhoneCatalog.verification_status == "verified")) or 0
        )
        missing_chipset_count = int(
            db.scalar(select(func.count(PhoneCatalog.id)).where(PhoneCatalog.chipset_name.is_(None))) or 0
        )
        enrichment_logs_count = int(db.scalar(select(func.count(SpecificationEnrichmentLog.id))) or 0)
        conflicts_count = int(db.scalar(select(func.count(DataConflict.id))) or 0)
        unresolved_conflicts_count = int(
            db.scalar(select(func.count(DataConflict.id)).where(DataConflict.review_status == "pending_review")) or 0
        )
        sources_count = int(db.scalar(select(func.count(DatasetSource.id))) or 0)
        providers = ensure_registered_providers(db)
        db.commit()

    return {
        "dialect": engine.dialect.name,
        "dataset_records_total": total_records,
        "phone_catalog_total": total_catalog,
        "summary_cards": {
            "chipset_completeness_pct": _pct("chipset_name"),
            "ram_completeness_pct": _pct("ram_gb"),
            "battery_completeness_pct": _pct("battery_health_pct"),
            "condition_completeness_pct": _pct("condition"),
            "launch_price_completeness_pct": _pct("launch_price_inr"),
            "brand_coverage": brand_count,
            "model_coverage": model_count,
            "regional_variant_coverage": regional_variant_count,
            "source_coverage": sources_count,
            "verified_catalog_entries": verified_catalog_count,
            "eligible_missing_chipset": missing_chipset_count,
            "successfully_enriched_logs": enrichment_logs_count,
            "unresolved_entries": missing_chipset_count,
            "total_conflicts": conflicts_count,
            "pending_review_conflicts": unresolved_conflicts_count,
        },
        "fields": field_stats,
        "providers": providers,
    }


def get_dataset_missing_values_report() -> dict[str, Any]:
    coverage = compute_data_coverage_report()
    quality = registry.quality_report or registry._read_json(QUALITY_REPORT_PATH) or {}
    return {
        "dataset_records_total": coverage["dataset_records_total"],
        "phone_catalog_total": coverage["phone_catalog_total"],
        "missing_values_by_field": [
            {
                "field": f["field"],
                "table": f["table"],
                "classification": f["classification"],
                "present_values": f["present_values"],
                "missing_values": f["missing_values"],
                "completeness_pct": f["completeness_pct"],
            }
            for f in coverage["fields"]
        ],
        "validation_exclusions": {
            "excluded_count": quality.get("excluded_count", quality.get("rejected_rows", 0)),
            "excluded_rows": quality.get("excluded_rows", []),
        },
    }


def get_source_quality_report() -> dict[str, Any]:
    with SessionLocal() as db:
        ds_rows = db.scalars(select(DatasetSource).order_by(DatasetSource.id.desc())).all()
        imp_rows = db.scalars(select(DatasetImport).order_by(DatasetImport.id.desc()).limit(10)).all()
        prov_rows = db.scalars(select(DataSource).order_by(DataSource.id.asc())).all()
        recent_conflicts = db.scalars(
            select(DataConflict).order_by(DataConflict.id.desc()).limit(20)
        ).all()

    return {
        "dataset_sources": [
            {
                "id": d.id,
                "name": d.name,
                "source_url": d.source_url,
                "license": d.license,
                "currency": d.currency,
                "is_synthetic": d.is_synthetic,
                "checksum": d.checksum,
                "imported_at": d.imported_at.isoformat() if d.imported_at else None,
            }
            for d in ds_rows
        ],
        "external_providers": [
            {
                "name": p.name,
                "provider_type": p.provider_type,
                "source_url": p.source_url,
                "license_reference": p.license_reference,
                "auth_required": p.auth_required,
                "reliability_score": p.reliability_score,
                "is_active": p.is_active,
            }
            for p in prov_rows
        ],
        "recent_imports": [
            {
                "id": imp.id,
                "original_filename": imp.original_filename,
                "records_received": imp.records_received,
                "records_valid": imp.records_valid,
                "records_rejected": imp.records_rejected,
                "import_status": imp.import_status,
                "created_at": imp.created_at.isoformat() if imp.created_at else None,
            }
            for imp in imp_rows
        ],
        "recent_conflicts": [
            {
                "id": c.id,
                "phone_catalog_id": c.phone_catalog_id,
                "field_name": c.field_name,
                "existing_value": c.existing_value,
                "incoming_value": c.incoming_value,
                "existing_source": c.existing_source,
                "incoming_source": c.incoming_source,
                "regional_variant": c.regional_variant,
                "review_status": c.review_status,
            }
            for c in recent_conflicts
        ],
    }
