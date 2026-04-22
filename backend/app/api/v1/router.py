from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    assets,
    work_orders,
    documents,
    chatbot,
    plc_events,
    qr_codes,
    reports,
)

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(assets.router, prefix="/assets", tags=["Assets"])
api_router.include_router(work_orders.router, prefix="/work-orders", tags=["Work Orders"])
api_router.include_router(documents.router, prefix="/documents", tags=["Documents"])
api_router.include_router(chatbot.router, prefix="/chatbot", tags=["AI Chatbot"])
api_router.include_router(plc_events.router, prefix="/plc", tags=["PLC Events"])
api_router.include_router(qr_codes.router, prefix="/qr", tags=["QR Codes"])
api_router.include_router(reports.router, prefix="/reports", tags=["Reports"])
