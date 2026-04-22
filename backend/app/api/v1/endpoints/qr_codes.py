"""
QR Code generation endpoint.
No auth required — the QR code only encodes a URL to the asset page,
which contains no sensitive data. The img tag in the browser cannot
send JWT headers so auth must be omitted here.
"""
import io

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.asset import Asset

router = APIRouter()


@router.get(
    "/{asset_id}",
    summary="Generate QR code PNG for an asset (no auth — encodes public URL only)",
    response_class=StreamingResponse,
)
async def generate_qr_code(
    asset_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    result = await db.execute(select(Asset).where(Asset.emaint_asset_id == asset_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    # Build full public URL so phone cameras can open it directly.
    # Respect X-Forwarded-* headers set by nginx.
    scheme = request.headers.get("X-Forwarded-Proto", request.url.scheme)
    host = request.headers.get("X-Forwarded-Host") or request.headers.get("Host") or request.url.netloc
    asset_url = f"{scheme}://{host}/assets/{asset_id}"

    img = qrcode.make(asset_url)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="image/png",
        headers={"Content-Disposition": f"inline; filename={asset_id}-qr.png"},
    )
