"""
Document repository endpoints.
- POST /api/v1/documents/upload — receive PDFs from the SMB sync edge service (API key auth)
- GET  /api/v1/documents/{asset_id}/tree — browse documents for an asset (JWT auth)
- GET  /api/v1/documents/{doc_id}/download — stream PDF to technician (JWT auth + access log)
"""
import hashlib
import os
from pathlib import Path

import structlog
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import get_current_user_id, require_edge_api_key
from app.db.session import get_db
from app.models.asset import Asset
from app.models.document import Document, DocumentType
from app.models.document_access_log import DocumentAccessLog
from app.schemas.document import DocumentOut
from app.tasks.doc_index import index_document

logger = structlog.get_logger()
router = APIRouter()

_ALLOWED_CONTENT_TYPES = {"application/pdf"}
_MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB per security spec


@router.post(
    "/upload",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_edge_api_key)],
    summary="Receive a PDF from the SMB sync edge service",
)
async def upload_document(
    file: UploadFile = File(...),
    smb_source_path: str = Form(...),
    content_hash: str = Form(...),
    doc_type: str = Form("other"),
    db: AsyncSession = Depends(get_db),
) -> Document:
    # Validate file size
    content = await file.read()
    if len(content) > _MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds 50 MB limit",
        )

    # Verify hash matches content
    actual_hash = hashlib.sha256(content).hexdigest()
    if actual_hash != content_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Content hash mismatch — file may be corrupt",
        )

    # Validate doc_type enum
    try:
        doc_type_enum = DocumentType(doc_type)
    except ValueError:
        doc_type_enum = DocumentType.other

    # Infer asset from SMB path structure: …/<asset_id>/…
    asset_id_str = _infer_asset_id(smb_source_path)
    asset = None
    if asset_id_str:
        result = await db.execute(
            select(Asset).where(Asset.emaint_asset_id == asset_id_str)
        )
        asset = result.scalar_one_or_none()

    if asset is None:
        # Fall back to a default/uncategorised asset (id=1 if seeded, else error)
        result = await db.execute(select(Asset).limit(1))
        asset = result.scalar_one_or_none()
        if asset is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No assets registered — seed at least one asset first",
            )

    # Persist file to storage volume
    storage_path = _save_file(content, file.filename or "document.pdf", asset.emaint_asset_id)

    # Upsert: if same source path already exists, update it
    existing_result = await db.execute(
        select(Document).where(Document.smb_source_path == smb_source_path)
    )
    doc = existing_result.scalar_one_or_none()

    title = Path(file.filename or smb_source_path).stem.replace("_", " ").title()

    if doc:
        doc.content_hash = content_hash
        doc.storage_path = storage_path
        doc.file_size_bytes = len(content)
        doc.doc_type = doc_type_enum
        doc.title = title
    else:
        doc = Document(
            asset_id=asset.id,
            doc_type=doc_type_enum,
            title=title,
            filename=file.filename or Path(smb_source_path).name,
            storage_path=storage_path,
            file_size_bytes=len(content),
            smb_source_path=smb_source_path,
            content_hash=content_hash,
        )
        db.add(doc)

    await db.commit()
    await db.refresh(doc)

    try:
        index_document.delay(doc.id)
    except Exception as exc:
        logger.warning("document_index_enqueue_failed", document_id=doc.id, error=str(exc))

    logger.info("document_synced", asset=asset.emaint_asset_id, filename=doc.filename, bytes=len(content))
    return doc


@router.post(
    "/reindex",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue document reindexing for the demo corpus",
)
async def reindex_documents(
    asset_id: str | None = None,
    db: AsyncSession = Depends(get_db),
    _user_id: int = Depends(get_current_user_id),
) -> dict:
    query = select(Document)
    if asset_id:
        result_asset = await db.execute(select(Asset).where(Asset.emaint_asset_id == asset_id))
        asset = result_asset.scalar_one_or_none()
        if asset is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
        query = query.where(Document.asset_id == asset.id)

    result = await db.execute(query.order_by(Document.id))
    docs = list(result.scalars().all())
    queued = 0
    for doc in docs:
        try:
            index_document.delay(doc.id)
            queued += 1
        except Exception as exc:
            logger.warning("document_index_enqueue_failed", document_id=doc.id, error=str(exc))

    return {"status": "queued", "count": queued}


@router.post(
    "/{asset_id}/upload",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a document from the browser (JWT auth)",
)
async def browser_upload_document(
    asset_id: str,
    file: UploadFile = File(...),
    doc_type: str = Form("other"),
    db: AsyncSession = Depends(get_db),
    _user_id: int = Depends(get_current_user_id),
) -> Document:
    result_asset = await db.execute(select(Asset).where(Asset.emaint_asset_id == asset_id))
    asset = result_asset.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    content = await file.read()
    if (file.content_type or "").lower() not in _ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Only PDF uploads are supported")
    if len(content) > _MAX_FILE_SIZE:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File exceeds 50 MB limit")

    try:
        doc_type_enum = DocumentType(doc_type)
    except ValueError:
        doc_type_enum = DocumentType.other

    import hashlib
    content_hash = hashlib.sha256(content).hexdigest()
    storage_path = _save_file(content, file.filename or "document.pdf", asset.emaint_asset_id)
    title = Path(file.filename or "document.pdf").stem.replace("_", " ").title()

    doc = Document(
        asset_id=asset.id,
        doc_type=doc_type_enum,
        title=title,
        filename=file.filename or "document.pdf",
        storage_path=storage_path,
        file_size_bytes=len(content),
        content_hash=content_hash,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    try:
        index_document.delay(doc.id)
    except Exception as exc:
        logger.warning("document_index_enqueue_failed", document_id=doc.id, error=str(exc))

    logger.info("browser_document_uploaded", asset=asset_id, filename=doc.filename)
    return doc


@router.get(
    "/{asset_id}/tree",
    response_model=list[DocumentOut],
    summary="List all documents for an asset",
)
async def get_document_tree(
    asset_id: str,
    db: AsyncSession = Depends(get_db),
    _user_id: int = Depends(get_current_user_id),
) -> list[Document]:
    result_asset = await db.execute(
        select(Asset).where(Asset.emaint_asset_id == asset_id)
    )
    asset = result_asset.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    result = await db.execute(
        select(Document)
        .where(Document.asset_id == asset.id)
        .order_by(Document.doc_type, Document.title)
    )
    return list(result.scalars().all())


@router.get(
    "/{doc_id}/download",
    summary="Stream a PDF to the technician (recorded in audit log)",
)
async def download_document(
    doc_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> FileResponse:
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    if not os.path.exists(doc.storage_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document file not found on storage")

    # Audit log
    log = DocumentAccessLog(user_id=user_id, document_id=doc.id)
    db.add(log)
    await db.commit()

    return FileResponse(doc.storage_path, media_type="application/pdf", filename=doc.filename)


# ---- helpers ----

def _infer_asset_id(smb_path: str) -> str | None:
    """
    Try to extract the asset ID from the SMB source path.
    Expects paths like: C:\\Docs\\MACHINE-001\\Electrical\\drawing.pdf
    or: \\\\server\\docs\\MACHINE-001\\manual.pdf
    """
    parts = Path(smb_path.replace("\\", "/")).parts
    for part in parts:
        upper = part.upper()
        if upper.startswith("MACHINE") or upper.startswith("ASSET") or upper.startswith("PLC-"):
            return part.upper()
    return None


def _save_file(content: bytes, filename: str, asset_id: str) -> str:
    """Save uploaded bytes to the document storage volume, return absolute path."""
    base = Path(settings.DOCUMENT_STORAGE_PATH) / asset_id
    base.mkdir(parents=True, exist_ok=True)
    dest = base / filename
    dest.write_bytes(content)
    return str(dest)
