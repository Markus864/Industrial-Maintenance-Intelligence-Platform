"""
Work Order CRUD + sign-on / sign-off endpoints.
- Create / list / get / update / delete
- Sign-on: records start timestamp
- Sign-off: records end timestamp, calculates downtime, triggers 5 Whys if > 120 min
- Corrective action: technician submits notes
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user_id
from app.db.session import get_db
from app.models.work_order import WorkOrder, WOStatus
from app.schemas.work_order import (
    CorrectiveActionPayload,
    SignOffPayload,
    SignOnPayload,
    WOCreate,
    WOOut,
    WOUpdate,
)

router = APIRouter()


async def _get_wo_or_404(wo_id: str, db: AsyncSession) -> WorkOrder:
    result = await db.execute(select(WorkOrder).where(WorkOrder.emaint_wo_id == wo_id))
    wo = result.scalar_one_or_none()
    if not wo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found")
    return wo


@router.post(
    "/",
    response_model=WOOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a work order",
)
async def create_work_order(
    payload: WOCreate,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> WorkOrder:
    existing = await db.execute(select(WorkOrder).where(WorkOrder.emaint_wo_id == payload.wo_id))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Work order ID already exists")
    wo = WorkOrder(
        emaint_wo_id=payload.wo_id,
        asset_id=payload.asset_id,
        description=payload.description,
        assigned_user_id=payload.assigned_user_id,
    )
    db.add(wo)
    await db.commit()
    await db.refresh(wo)
    return wo


@router.get("/", response_model=list[WOOut], summary="List work orders")
async def list_work_orders(
    asset_id: int | None = None,
    status_filter: WOStatus | None = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> list[WorkOrder]:
    query = select(WorkOrder)
    if asset_id is not None:
        query = query.where(WorkOrder.asset_id == asset_id)
    if status_filter is not None:
        query = query.where(WorkOrder.status == status_filter)
    result = await db.execute(query.order_by(WorkOrder.created_at.desc()).limit(limit))
    return list(result.scalars().all())


@router.get("/{wo_id}", response_model=WOOut, summary="Get work order by ID")
async def get_work_order(
    wo_id: str,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> WorkOrder:
    return await _get_wo_or_404(wo_id, db)


@router.put("/{wo_id}", response_model=WOOut, summary="Update work order")
async def update_work_order(
    wo_id: str,
    payload: WOUpdate,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> WorkOrder:
    wo = await _get_wo_or_404(wo_id, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(wo, field, value)
    await db.commit()
    await db.refresh(wo)
    return wo


@router.delete("/{wo_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete work order")
async def delete_work_order(
    wo_id: str,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> None:
    wo = await _get_wo_or_404(wo_id, db)
    await db.delete(wo)
    await db.commit()


@router.post("/{wo_id}/sign-on", response_model=WOOut, summary="Technician signs on to work order")
async def sign_on(
    wo_id: str,
    payload: SignOnPayload,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkOrder:
    wo = await _get_wo_or_404(wo_id, db)
    if wo.sign_on_at:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Work order already signed on")
    wo.sign_on_at = payload.signed_on_at or datetime.now(timezone.utc).replace(tzinfo=None)
    wo.status = WOStatus.in_progress
    wo.assigned_user_id = wo.assigned_user_id or user_id
    await db.commit()
    await db.refresh(wo)
    return wo


@router.post("/{wo_id}/sign-off", response_model=WOOut, summary="Technician signs off work order")
async def sign_off(
    wo_id: str,
    payload: SignOffPayload,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> WorkOrder:
    wo = await _get_wo_or_404(wo_id, db)
    if not wo.sign_on_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Must sign on before signing off")
    if wo.sign_off_at:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Work order already signed off")

    sign_off_time = payload.signed_off_at or datetime.now(timezone.utc).replace(tzinfo=None)
    wo.sign_off_at = sign_off_time

    # Calculate downtime in minutes
    delta = sign_off_time - wo.sign_on_at
    wo.downtime_minutes = int(delta.total_seconds() / 60)

    trigger_five_whys = wo.downtime_minutes > 120

    if trigger_five_whys:
        wo.five_whys_triggered = True

    if payload.corrective_action:
        wo.corrective_action_raw = payload.corrective_action

    wo.status = WOStatus.completed
    await db.commit()
    await db.refresh(wo)

    # Enqueue AFTER commit so a broker hiccup never aborts the sign-off
    if trigger_five_whys:
        try:
            from app.tasks.five_whys import generate_five_whys
            generate_five_whys.delay(wo.id)
        except Exception:
            pass  # Task will be retried; sign-off must not fail because of this

    return wo


@router.post("/{wo_id}/corrective-action", response_model=WOOut, summary="Submit corrective action notes")
async def submit_corrective_action(
    wo_id: str,
    payload: CorrectiveActionPayload,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> WorkOrder:
    wo = await _get_wo_or_404(wo_id, db)
    wo.corrective_action_raw = payload.corrective_action
    await db.commit()
    await db.refresh(wo)
    return wo
