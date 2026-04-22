"""
Supervisor / Management reporting endpoints.
- Downtime summary by asset for a date range
- Work order activity summary
"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user_id
from app.db.session import get_db
from app.models.asset import Asset
from app.models.document import Document
from app.models.five_whys import FiveWhys
from app.models.plc_event import PLCEvent
from app.models.work_order import WOStatus, WorkOrder

router = APIRouter()


class DowntimeRow(BaseModel):
    asset_id: str
    asset_name: str
    work_order_count: int
    total_downtime_minutes: int
    five_whys_count: int


class DowntimeReport(BaseModel):
    from_date: datetime
    to_date: datetime
    rows: list[DowntimeRow]
    total_downtime_minutes: int


class DashboardSummary(BaseModel):
    asset_count: int
    document_count: int
    open_work_orders: int
    in_progress_work_orders: int
    completed_work_orders_7d: int
    plc_events_24h: int
    five_whys_ready: int


@router.get("/summary", response_model=DashboardSummary, summary="Dashboard summary for the demo")
async def dashboard_summary(
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> DashboardSummary:
    now = datetime.utcnow()
    seven_days_ago = now - timedelta(days=7)
    one_day_ago = now - timedelta(days=1)

    asset_count = await db.scalar(select(func.count()).select_from(Asset)) or 0
    document_count = await db.scalar(select(func.count()).select_from(Document)) or 0
    open_work_orders = await db.scalar(
        select(func.count()).select_from(WorkOrder).where(WorkOrder.status == WOStatus.open)
    ) or 0
    in_progress_work_orders = await db.scalar(
        select(func.count()).select_from(WorkOrder).where(WorkOrder.status == WOStatus.in_progress)
    ) or 0
    completed_work_orders_7d = await db.scalar(
        select(func.count())
        .select_from(WorkOrder)
        .where(WorkOrder.status.in_([WOStatus.completed, WOStatus.closed]))
        .where(WorkOrder.updated_at >= seven_days_ago)
    ) or 0
    plc_events_24h = await db.scalar(
        select(func.count()).select_from(PLCEvent).where(PLCEvent.occurred_at >= one_day_ago)
    ) or 0
    five_whys_ready = await db.scalar(select(func.count()).select_from(FiveWhys)) or 0

    return DashboardSummary(
        asset_count=int(asset_count),
        document_count=int(document_count),
        open_work_orders=int(open_work_orders),
        in_progress_work_orders=int(in_progress_work_orders),
        completed_work_orders_7d=int(completed_work_orders_7d),
        plc_events_24h=int(plc_events_24h),
        five_whys_ready=int(five_whys_ready),
    )


@router.get("/downtime", response_model=DowntimeReport, summary="Downtime summary by asset")
async def downtime_report(
    days: int = 30,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> DowntimeReport:
    to_date = datetime.utcnow()
    from_date = to_date - timedelta(days=days)

    result = await db.execute(
        select(
            Asset.emaint_asset_id,
            Asset.name,
            func.count(WorkOrder.id).label("wo_count"),
            func.coalesce(func.sum(WorkOrder.downtime_minutes), 0).label("total_downtime"),
            func.sum(cast(WorkOrder.five_whys_triggered, Integer)).label("five_whys_count"),
        )
        .join(WorkOrder, WorkOrder.asset_id == Asset.id)
        .where(WorkOrder.created_at >= from_date)
        .where(WorkOrder.created_at <= to_date)
        .group_by(Asset.id, Asset.emaint_asset_id, Asset.name)
        .order_by(func.coalesce(func.sum(WorkOrder.downtime_minutes), 0).desc())
    )

    rows = [
        DowntimeRow(
            asset_id=row.emaint_asset_id,
            asset_name=row.name,
            work_order_count=row.wo_count,
            total_downtime_minutes=int(row.total_downtime or 0),
            five_whys_count=int(row.five_whys_count or 0),
        )
        for row in result.all()
    ]

    return DowntimeReport(
        from_date=from_date,
        to_date=to_date,
        rows=rows,
        total_downtime_minutes=sum(r.total_downtime_minutes for r in rows),
    )


@router.get("/five-whys/{wo_id}", summary="5 Whys report for a work order")
async def five_whys_report(
    wo_id: str,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> dict:
    result = await db.execute(
        select(WorkOrder).where(WorkOrder.emaint_wo_id == wo_id)
    )
    wo = result.scalar_one_or_none()
    if wo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found")

    return {
        "wo_id": wo.emaint_wo_id,
        "five_whys_triggered": wo.five_whys_triggered,
        "downtime_minutes": wo.downtime_minutes,
        "corrective_action_raw": wo.corrective_action_raw,
        "corrective_action_refined": wo.corrective_action_refined,
        "status": wo.status,
    }
