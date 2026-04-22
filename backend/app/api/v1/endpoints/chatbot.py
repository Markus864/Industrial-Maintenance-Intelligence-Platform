"""
AI Chatbot endpoints (Phase 3).
- POST /chatbot/chat — multi-turn AI assistant with work order context
- POST /chatbot/refine-corrective-action — AI-polish a technician's notes
- GET  /chatbot/five-whys/{wo_id} — retrieve auto-generated 5 Whys RCA
- POST /chatbot/five-whys/{wo_id}/trigger — manually kick off 5 Whys generation
"""
import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import get_current_user_id
from app.db.session import get_db
from app.models.asset import Asset
from app.models.document import Document
from app.models.five_whys import FiveWhys
from app.models.plc_event import PLCEvent
from app.models.work_order import WorkOrder
from app.schemas.chatbot import (
    ChatCitation,
    ChatRequest,
    ChatResponse,
    FiveWhysOut,
    RefineRequest,
    RefineResponse,
)
from app.services.ai import chat_async, chat_async_with_model

router = APIRouter()
_TOKEN_RE = re.compile(r"[A-Z0-9]{3,}", re.IGNORECASE)

_MAINTENANCE_SYSTEM = (
    "You are an expert industrial maintenance assistant. "
    "Help technicians diagnose faults, interpret PLC data, and write clear corrective action reports. "
    "Be concise and practical. Prefer grounded advice using the supplied work order, document, and fault context. "
    "If the provided context is insufficient, say what is missing instead of fabricating details."
)


async def _get_wo_context(work_order_id: int, db: AsyncSession) -> WorkOrder:
    result = await db.execute(select(WorkOrder).where(WorkOrder.id == work_order_id))
    wo = result.scalar_one_or_none()
    if wo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found")
    return wo


def _wo_context_prefix(wo: WorkOrder) -> str:
    lines = [
        f"[Work Order: {wo.emaint_wo_id}]",
        f"Description: {wo.description or 'N/A'}",
        f"Status: {wo.status.value}",
    ]
    if wo.downtime_minutes is not None:
        lines.append(f"Downtime: {wo.downtime_minutes} min")
    if wo.corrective_action_raw:
        lines.append(f"Technician notes: {wo.corrective_action_raw}")
    return "\n".join(lines)


def _tokenize(value: str) -> set[str]:
    return {token.upper() for token in _TOKEN_RE.findall(value)}


def _best_excerpt(text: str, query_tokens: set[str]) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= 280:
        return normalized
    if not query_tokens:
        return normalized[:280].strip()

    upper = normalized.upper()
    positions = [upper.find(token) for token in query_tokens if upper.find(token) >= 0]
    if not positions:
        return normalized[:280].strip()

    start = max(min(positions) - 90, 0)
    end = min(start + 280, len(normalized))
    return normalized[start:end].strip()


async def _get_asset(wo: WorkOrder, db: AsyncSession) -> Asset | None:
    result = await db.execute(select(Asset).where(Asset.id == wo.asset_id))
    return result.scalar_one_or_none()


async def _get_document_context(asset_id: int, question: str, db: AsyncSession) -> tuple[list[str], list[ChatCitation]]:
    result = await db.execute(
        select(Document)
        .where(Document.asset_id == asset_id)
        .where(Document.extracted_text.is_not(None))
        .order_by(Document.indexed_at.desc().nullslast(), Document.synced_at.desc())
    )
    docs = list(result.scalars().all())
    if not docs:
        return [], []

    query_tokens = _tokenize(question)
    scored: list[tuple[int, Document, str]] = []
    for doc in docs:
        haystack = f"{doc.title}\n{doc.extracted_text or ''}"
        overlap = query_tokens & _tokenize(haystack)
        if not overlap:
            continue
        excerpt = _best_excerpt(doc.extracted_text or "", query_tokens)
        scored.append((len(overlap), doc, excerpt))

    if not scored:
        fallback_docs = docs[:2]
        context = [
            f"[Document] {doc.title}\n{_best_excerpt(doc.extracted_text or '', set())}"
            for doc in fallback_docs
            if doc.extracted_text
        ]
        citations = [
            ChatCitation(kind="document", title=doc.title, detail=doc.doc_type.value.replace("_", " "))
            for doc in fallback_docs
            if doc.extracted_text
        ]
        return context, citations

    scored.sort(key=lambda item: item[0], reverse=True)
    top = scored[:3]
    context = [f"[Document] {doc.title}\n{excerpt}" for _, doc, excerpt in top]
    citations = [
        ChatCitation(
            kind="document",
            title=doc.title,
            detail=doc.doc_type.value.replace("_", " "),
        )
        for _, doc, _ in top
    ]
    return context, citations


async def _get_fault_context(asset_id: int, db: AsyncSession) -> tuple[list[str], list[ChatCitation]]:
    result = await db.execute(
        select(PLCEvent)
        .where(PLCEvent.asset_id == asset_id)
        .order_by(PLCEvent.occurred_at.desc())
        .limit(3)
    )
    events = list(result.scalars().all())
    context = [
        f"[Recent Fault] {event.fault_code} at {event.occurred_at.isoformat()} — {event.fault_description or 'No description'}"
        for event in events
    ]
    citations = [
        ChatCitation(
            kind="fault",
            title=event.fault_code,
            detail=event.occurred_at.isoformat(),
        )
        for event in events
    ]
    return context, citations


async def _get_related_work_order_context(wo: WorkOrder, db: AsyncSession) -> tuple[list[str], list[ChatCitation]]:
    result = await db.execute(
        select(WorkOrder)
        .where(WorkOrder.asset_id == wo.asset_id)
        .where(WorkOrder.id != wo.id)
        .order_by(WorkOrder.created_at.desc())
        .limit(3)
    )
    work_orders = list(result.scalars().all())
    context = []
    citations: list[ChatCitation] = []
    for item in work_orders:
        context.append(
            f"[Related Work Order] {item.emaint_wo_id} — {item.status.value} — "
            f"{item.description or 'No description'}"
        )
        citations.append(
            ChatCitation(
                kind="work_order",
                title=item.emaint_wo_id,
                detail=item.status.value,
            )
        )
    return context, citations


async def _build_chat_context(wo: WorkOrder, question: str, db: AsyncSession) -> tuple[str, list[ChatCitation]]:
    asset = await _get_asset(wo, db)
    sections = [_wo_context_prefix(wo)]
    citations: list[ChatCitation] = []

    if asset is not None:
        sections.append(
            "\n".join(
                [
                    f"[Asset: {asset.emaint_asset_id}]",
                    f"Name: {asset.name}",
                    f"Location: {asset.location or 'N/A'}",
                    f"PLC IP: {asset.plc_ip_address or 'N/A'}",
                ]
            )
        )
        citations.append(
            ChatCitation(kind="asset", title=asset.emaint_asset_id, detail=asset.name)
        )

        document_context, document_citations = await _get_document_context(asset.id, question, db)
        fault_context, fault_citations = await _get_fault_context(asset.id, db)
        related_wo_context, related_wo_citations = await _get_related_work_order_context(wo, db)
        sections.extend(document_context)
        sections.extend(fault_context)
        sections.extend(related_wo_context)
        citations.extend(document_citations)
        citations.extend(fault_citations)
        citations.extend(related_wo_citations)

    return "\n\n".join(section for section in sections if section.strip()), citations


@router.post("/chat", response_model=ChatResponse, summary="AI maintenance assistant chat")
async def chat(
    body: ChatRequest,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> ChatResponse:
    wo = await _get_wo_context(body.work_order_id, db)
    latest_user_message = next((m.content for m in reversed(body.messages) if m.role == "user"), "")
    context, citations = await _build_chat_context(wo, latest_user_message, db)

    # Prepend work order context to the first user message
    messages = [m.model_dump() for m in body.messages]
    if messages and messages[0]["role"] == "user":
        messages[0]["content"] = f"{context}\n\n{messages[0]['content']}"

    reply, model_used = await chat_async_with_model(_MAINTENANCE_SYSTEM, messages)
    return ChatResponse(message=reply, model=model_used, citations=citations[:6])


@router.post(
    "/refine-corrective-action",
    response_model=RefineResponse,
    summary="AI-refine technician corrective action notes",
)
async def refine_corrective_action(
    body: RefineRequest,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> RefineResponse:
    wo = await _get_wo_context(body.work_order_id, db)
    prompt = (
        f"{_wo_context_prefix(wo)}\n\n"
        f"Raw technician notes:\n{body.corrective_action}\n\n"
        "Rewrite these notes as a clear, professional corrective action report suitable for a CMMS. "
        "Keep it factual, under 200 words, and preserve all technical details."
    )
    refined = await chat_async(
        "You are a technical writing assistant for industrial maintenance records.",
        [{"role": "user", "content": prompt}],
    )

    # Persist refined text to the work order
    result = await db.execute(select(WorkOrder).where(WorkOrder.id == body.work_order_id))
    wo_obj = result.scalar_one_or_none()
    if wo_obj:
        wo_obj.corrective_action_refined = refined
        await db.commit()

    return RefineResponse(refined=refined, model=settings.AI_MODEL)


@router.get(
    "/five-whys/{wo_id}",
    response_model=FiveWhysOut,
    summary="Get 5 Whys RCA for a work order",
)
async def get_five_whys(
    wo_id: str,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> FiveWhys:
    # Resolve wo_id string → internal id
    wo_result = await db.execute(select(WorkOrder).where(WorkOrder.emaint_wo_id == wo_id))
    wo = wo_result.scalar_one_or_none()
    if wo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found")

    result = await db.execute(select(FiveWhys).where(FiveWhys.work_order_id == wo.id))
    fw = result.scalar_one_or_none()
    if fw is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="5 Whys not yet generated")
    return fw


@router.post(
    "/five-whys/{wo_id}/trigger",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Manually trigger 5 Whys RCA generation",
)
async def trigger_five_whys(
    wo_id: str,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> dict:
    wo_result = await db.execute(select(WorkOrder).where(WorkOrder.emaint_wo_id == wo_id))
    wo = wo_result.scalar_one_or_none()
    if wo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found")

    from app.tasks.five_whys import generate_five_whys
    generate_five_whys.delay(wo.id)
    return {"status": "queued", "work_order_id": wo.id}
