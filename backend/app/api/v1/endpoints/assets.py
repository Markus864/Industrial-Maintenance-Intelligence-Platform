"""
Asset CRUD endpoints.
- Create / list / get / update / delete assets
- Asset document tree (delegates to documents router)
- Asset work order list
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user_id
from app.db.session import get_db
from app.models.asset import Asset
from app.models.work_order import WorkOrder
from app.schemas.asset import AssetCreate, AssetOut, AssetUpdate
from app.schemas.work_order import WOOut

router = APIRouter()


async def _get_asset_or_404(asset_id: str, db: AsyncSession) -> Asset:
    result = await db.execute(select(Asset).where(Asset.emaint_asset_id == asset_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset


@router.post(
    "/",
    response_model=AssetOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new asset",
)
async def create_asset(
    payload: AssetCreate,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> Asset:
    existing = await db.execute(select(Asset).where(Asset.emaint_asset_id == payload.asset_id))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Asset ID already exists")
    asset = Asset(
        emaint_asset_id=payload.asset_id,
        name=payload.name,
        description=payload.description,
        location=payload.location,
        plc_ip_address=payload.plc_ip_address,
        plc_rack=payload.plc_rack,
        plc_slot=payload.plc_slot,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return asset


@router.get("/", response_model=list[AssetOut], summary="List all assets")
async def list_assets(
    active_only: bool = True,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> list[Asset]:
    query = select(Asset)
    if active_only:
        query = query.where(Asset.is_active == True)  # noqa: E712
    result = await db.execute(query.order_by(Asset.name))
    return list(result.scalars().all())


@router.get("/{asset_id}", response_model=AssetOut, summary="Get asset by ID")
async def get_asset(
    asset_id: str,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> Asset:
    return await _get_asset_or_404(asset_id, db)


@router.put("/{asset_id}", response_model=AssetOut, summary="Update asset")
async def update_asset(
    asset_id: str,
    payload: AssetUpdate,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> Asset:
    asset = await _get_asset_or_404(asset_id, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(asset, field, value)
    await db.commit()
    await db.refresh(asset)
    return asset


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete asset")
async def delete_asset(
    asset_id: str,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> None:
    asset = await _get_asset_or_404(asset_id, db)
    await db.delete(asset)
    await db.commit()


@router.get("/{asset_id}/work-orders", response_model=list[WOOut], summary="List work orders for asset")
async def get_asset_work_orders(
    asset_id: str,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> list[WorkOrder]:
    asset = await _get_asset_or_404(asset_id, db)
    result = await db.execute(
        select(WorkOrder).where(WorkOrder.asset_id == asset.id).order_by(WorkOrder.created_at.desc())
    )
    return list(result.scalars().all())
