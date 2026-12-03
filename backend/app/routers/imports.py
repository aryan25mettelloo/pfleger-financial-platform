from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.config import get_settings
from app.dependencies import DbSession, require_roles
from app.imports import (
    ImportValidationError,
    detect_mapping,
    normalized_rows,
    read_source_file,
    row_fingerprint,
)
from app.models import FinancialTransaction, ImportBatch, User
from app.schemas import ImportBatchRead

router = APIRouter(prefix="/imports", tags=["financial imports"])
DATASET_TYPES = {"sales", "purchases", "sales_returns", "purchase_returns"}


def serialize_batch(batch: ImportBatch, db: Session) -> ImportBatchRead:
    submitter = db.get(User, batch.uploaded_by_id)
    approver = db.get(User, batch.approved_by_id) if batch.approved_by_id else None
    return ImportBatchRead(
        id=batch.id,
        source_filename=batch.source_filename,
        dataset_type=batch.dataset_type,
        status=batch.status,
        uploaded_by=submitter.username if submitter else "unknown",
        approved_by=approver.username if approver else None,
        uploaded_at=batch.uploaded_at,
        approved_at=batch.approved_at,
        row_count=batch.row_count,
        inserted_count=batch.inserted_count,
        duplicate_count=batch.duplicate_count,
        excluded_count=(
            max(0, batch.row_count - batch.inserted_count - batch.duplicate_count)
            if batch.status in {"pending_review", "approved"}
            else 0
        ),
        column_mapping=batch.column_mapping or {},
        validation_errors=batch.validation_errors or [],
    )


@router.get("", response_model=list[ImportBatchRead])
def list_imports(
    db: DbSession,
    user: Annotated[User, Depends(require_roles("administrator", "finance_employee"))],
    limit: int = Query(default=50, ge=1, le=200),
) -> list[ImportBatchRead]:
    batches = db.scalars(select(ImportBatch).order_by(ImportBatch.uploaded_at.desc()).limit(limit)).all()
    return [serialize_batch(batch, db) for batch in batches]


@router.post("", response_model=ImportBatchRead, status_code=status.HTTP_201_CREATED)
async def upload_import(
    db: DbSession,
    user: Annotated[User, Depends(require_roles("administrator", "finance_employee"))],
    dataset_type: str = Query(...),
    file: UploadFile = File(...),
) -> ImportBatchRead:
    if dataset_type not in DATASET_TYPES:
        raise HTTPException(status_code=422, detail=f"dataset_type must be one of {sorted(DATASET_TYPES)}")
    filename = Path((file.filename or "upload").replace("\\", "/")).name
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds the configured size limit")
    try:
        frame = read_source_file(filename, content)
        mapping = detect_mapping(list(frame.columns), dataset_type)
        rows, warnings = normalized_rows(frame, mapping, dataset_type)
    except ImportValidationError as exc:
        batch = ImportBatch(
            source_filename=filename,
            dataset_type=dataset_type,
            status="rejected",
            uploaded_by_id=user.id,
            row_count=len(frame.index),
            column_mapping=exc.mapping,
            validation_errors=[{"mapping": exc.mapping}, *exc.errors],
        )
        db.add(batch)
        db.flush()
        record_audit(
            db,
            actor_user_id=user.id,
            event_type="import.rejected",
            entity_type="import_batch",
            entity_id=str(batch.id),
            details={"errors": len(exc.errors)},
        )
        db.commit()
        raise HTTPException(status_code=422, detail={"batch_id": batch.id, "errors": exc.errors, "mapping": exc.mapping}) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    occurrences: Counter[str] = Counter()
    fingerprints: list[str] = []
    for row in rows:
        base_fingerprint = row_fingerprint(row)
        occurrences[base_fingerprint] += 1
        fingerprints.append(row_fingerprint(row, occurrences[base_fingerprint]))
    existing: set[str] = set()
    for offset in range(0, len(fingerprints), 1000):
        existing.update(
            db.scalars(
                select(FinancialTransaction.row_fingerprint).where(
                    FinancialTransaction.row_fingerprint.in_(fingerprints[offset : offset + 1000])
                )
            ).all()
        )
    batch = ImportBatch(
        source_filename=filename,
        dataset_type=dataset_type,
        status="pending_review",
        uploaded_by_id=user.id,
        row_count=len(frame.index),
        column_mapping=mapping,
        validation_errors=warnings,
    )
    db.add(batch)
    db.flush()
    inserted = 0
    seen_in_file: set[str] = set()
    for row, fingerprint in zip(rows, fingerprints, strict=True):
        if fingerprint in existing or fingerprint in seen_in_file:
            batch.duplicate_count += 1
            continue
        seen_in_file.add(fingerprint)
        db.add(FinancialTransaction(batch_id=batch.id, row_fingerprint=fingerprint, **row))
        inserted += 1
    batch.inserted_count = inserted
    record_audit(
        db,
        actor_user_id=user.id,
        event_type="import.uploaded",
        entity_type="import_batch",
        entity_id=str(batch.id),
        details={
            "dataset_type": dataset_type,
            "row_count": len(frame.index),
            "inserted_count": inserted,
            "duplicate_count": batch.duplicate_count,
            "excluded_count": batch.row_count - inserted - batch.duplicate_count,
        },
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A matching transaction was imported concurrently; retry the upload") from None
    db.refresh(batch)
    return serialize_batch(batch, db)


@router.post("/{batch_id}/approve", response_model=ImportBatchRead)
def approve_import(
    batch_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_roles("administrator"))],
) -> ImportBatchRead:
    batch = db.get(ImportBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Import batch not found")
    if batch.status != "pending_review":
        raise HTTPException(status_code=409, detail=f"Only pending imports can be approved (status: {batch.status})")
    batch.status = "approved"
    batch.approved_by_id = actor.id
    batch.approved_at = datetime.now(timezone.utc)
    record_audit(
        db,
        actor_user_id=actor.id,
        event_type="import.approved",
        entity_type="import_batch",
        entity_id=str(batch.id),
    )
    db.commit()
    db.refresh(batch)
    return serialize_batch(batch, db)
