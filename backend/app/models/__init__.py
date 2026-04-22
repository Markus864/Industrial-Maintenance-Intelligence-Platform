# Import all models here so Alembic autogenerate can detect them
from app.models.user import User
from app.models.asset import Asset
from app.models.work_order import WorkOrder
from app.models.document import Document
from app.models.plc_event import PLCEvent
from app.models.chatbot_session import ChatbotSession
from app.models.five_whys import FiveWhys
from app.models.document_access_log import DocumentAccessLog
