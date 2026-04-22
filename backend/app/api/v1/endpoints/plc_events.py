"""
PLC Event ingestion endpoint.
- POST /api/v1/plc/events — receive S7 fault events from the edge service
- Authenticated via X-API-Key header (edge service only)
- Resolves asset by canonical asset ID (with optional demo aliases), writes to plc_events table
- Auto-generates a fault log document in the asset's document repository
"""
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import require_edge_api_key
from app.db.session import get_db
from app.models.asset import Asset
from app.models.document import Document, DocumentType
from app.models.plc_event import PLCEvent
from app.models.work_order import WOStatus, WorkOrder
from app.schemas.plc_event import PLCEventIngest, PLCEventOut

logger = structlog.get_logger()
router = APIRouter()
_AUTO_WO_MARKER_PREFIX = "[AUTO-PLC:"


def _resolve_asset_alias(requested_asset_id: str) -> str:
    normalized = requested_asset_id.strip()
    return settings.DEMO_PLC_ASSET_ID_ALIASES.get(normalized, normalized)


async def _get_asset_for_event(requested_asset_id: str, db: AsyncSession) -> tuple[Asset | None, str]:
    canonical_asset_id = _resolve_asset_alias(requested_asset_id)
    result = await db.execute(
        select(Asset).where(Asset.emaint_asset_id == canonical_asset_id)
    )
    return result.scalar_one_or_none(), canonical_asset_id


def _normalize_occurrence_time(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _build_auto_wo_marker(fault_code: str) -> str:
    return f"{_AUTO_WO_MARKER_PREFIX}{fault_code}]"


def _sanitize_wo_suffix(value: str) -> str:
    cleaned = re.sub(r"[^A-Z0-9]+", "-", value.upper()).strip("-")
    return cleaned or "PLC"


def _build_demo_wo_id(event: PLCEvent) -> str:
    prefix = _sanitize_wo_suffix(settings.DEMO_PLC_WORK_ORDER_PREFIX)[:20]
    fault_suffix = _sanitize_wo_suffix(event.fault_code)[:20]
    return f"{prefix}-{event.id:06d}-{fault_suffix}"


async def _find_open_auto_wo(asset_db_id: int, fault_code: str, db: AsyncSession) -> WorkOrder | None:
    marker = _build_auto_wo_marker(fault_code)
    result = await db.execute(
        select(WorkOrder)
        .where(WorkOrder.asset_id == asset_db_id)
        .where(WorkOrder.status.in_([WOStatus.open, WOStatus.in_progress]))
        .where(WorkOrder.description.contains(marker))
        .order_by(WorkOrder.created_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def _auto_create_demo_work_order(asset: Asset, event: PLCEvent, db: AsyncSession) -> WorkOrder | None:
    if not settings.DEMO_PLC_AUTO_CREATE_WORK_ORDERS:
        return None

    existing = await _find_open_auto_wo(asset.id, event.fault_code, db)
    if existing is not None:
        logger.info(
            "demo_plc_work_order_reused",
            asset_id=asset.emaint_asset_id,
            work_order_id=existing.emaint_wo_id,
            fault_code=event.fault_code,
        )
        return existing

    marker = _build_auto_wo_marker(event.fault_code)
    description_lines = [
        f"{marker} Demo-generated from PLC fault ingestion.",
        f"Asset: {asset.emaint_asset_id} ({asset.name})",
        f"Fault Code: {event.fault_code}",
        f"Occurred At: {event.occurred_at.isoformat()}",
    ]
    if event.fault_description:
        description_lines.append(f"Fault Description: {event.fault_description}")
    if event.raw_payload:
        description_lines.append(f"Raw Payload: {event.raw_payload}")

    work_order = WorkOrder(
        emaint_wo_id=_build_demo_wo_id(event),
        asset_id=asset.id,
        assigned_user_id=settings.DEMO_PLC_WORK_ORDER_ASSIGNED_USER_ID,
        description="\n".join(description_lines),
    )
    db.add(work_order)
    await db.commit()
    await db.refresh(work_order)

    logger.info(
        "demo_plc_work_order_created",
        asset_id=asset.emaint_asset_id,
        work_order_id=work_order.emaint_wo_id,
        fault_code=event.fault_code,
    )
    return work_order


def _write_fault_log(asset_id: str, event: PLCEvent) -> tuple[str, str, int]:
    """Write a plain-text fault log file. Returns (storage_path, content_hash, size_bytes)."""
    lines = [
        f"FAULT LOG — {asset_id}",
        f"Generated : {datetime.now(timezone.utc).isoformat()}",
        f"Occurred  : {event.occurred_at.isoformat()}",
        f"Fault Code: {event.fault_code}",
    ]
    if event.fault_description:
        lines.append(f"Description: {event.fault_description}")
    if event.raw_payload:
        lines.append(f"Raw Payload: {event.raw_payload}")

    content = "\n".join(lines).encode()
    content_hash = hashlib.sha256(content).hexdigest()

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"fault_{event.fault_code}_{timestamp}.txt"

    base = Path(settings.DOCUMENT_STORAGE_PATH) / asset_id / "fault_logs"
    base.mkdir(parents=True, exist_ok=True)
    dest = base / filename
    dest.write_bytes(content)

    return str(dest), content_hash, len(content), filename


@router.post(
    "/events",
    response_model=PLCEventOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_edge_api_key)],
    summary="Ingest a PLC fault event from the edge service",
)
async def ingest_plc_event(
    body: PLCEventIngest,
    db: AsyncSession = Depends(get_db),
) -> PLCEvent:
    asset, canonical_asset_id = await _get_asset_for_event(body.asset_id, db)
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"Asset '{body.asset_id}' not found"
                if canonical_asset_id == body.asset_id
                else f"Asset '{body.asset_id}' not found (resolved alias '{canonical_asset_id}')"
            ) + " — register it in the admin portal first",
        )

    event = PLCEvent(
        asset_id=asset.id,
        fault_code=body.fault_code,
        fault_description=body.fault_description,
        raw_payload=body.raw_payload,
        occurred_at=_normalize_occurrence_time(body.occurred_at),
    )
    db.add(event)
    await db.flush()  # Get event.id without committing

    # Write fault log document
    try:
        storage_path, content_hash, size_bytes, filename = _write_fault_log(asset.emaint_asset_id, event)
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        doc = Document(
            asset_id=asset.id,
            doc_type=DocumentType.fault_log,
            title=f"Fault: {body.fault_code} — {timestamp}",
            filename=filename,
            storage_path=storage_path,
            file_size_bytes=size_bytes,
            content_hash=content_hash,
        )
        db.add(doc)
    except Exception as exc:
        logger.warning("fault_log_write_failed", error=str(exc))

    await db.commit()
    await db.refresh(event)

    logger.info(
        "plc_event_ingested",
        requested_asset_id=body.asset_id,
        asset=asset.emaint_asset_id,
        fault_code=body.fault_code,
        occurred_at=body.occurred_at.isoformat(),
    )

    try:
        await _auto_create_demo_work_order(asset, event, db)
    except Exception as exc:
        await db.rollback()
        logger.warning(
            "demo_plc_work_order_create_failed",
            asset_id=asset.emaint_asset_id,
            fault_code=body.fault_code,
            error=str(exc),
        )

    return event


@router.get(
    "/events",
    response_model=list[PLCEventOut],
    dependencies=[Depends(require_edge_api_key)],
    summary="List recent PLC fault events (admin/supervisor)",
)
async def list_plc_events(
    asset_id: str | None = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
) -> list[PLCEvent]:
    query = select(PLCEvent).order_by(PLCEvent.occurred_at.desc()).limit(limit)
    if asset_id and asset_id.strip():
        asset, _ = await _get_asset_for_event(asset_id.strip(), db)
        if asset:
            query = query.where(PLCEvent.asset_id == asset.id)
    result = await db.execute(query)
    return list(result.scalars().all())
