"""
Celery task: auto-generate 5 Whys RCA via Gemini.
Triggered when work order downtime exceeds 120 minutes at sign-off.
Uses synchronous SQLAlchemy + synchronous Gemini call (Celery is not async-native).
"""
import json
import re
from datetime import datetime

import structlog

from app.core.config import settings
from app.tasks.celery_app import celery_app

logger = structlog.get_logger()

_FIVE_WHYS_SYSTEM = (
    "You are an expert industrial maintenance engineer specialising in root cause analysis. "
    "Always respond with valid JSON only — no markdown, no prose outside the JSON object."
)

_FIVE_WHYS_PROMPT = """Perform a 5 Whys root cause analysis for the following work order.

Work Order: {wo_id}
Asset: {asset_id}
Description: {description}
Corrective Action: {corrective_action}
Downtime: {downtime} minutes

Return ONLY a JSON object with these exact keys:
{{
  "why_1": "First why question and answer",
  "why_2": "Second why question and answer",
  "why_3": "Third why question and answer",
  "why_4": "Fourth why question and answer",
  "why_5": "Fifth why question and answer",
  "root_cause": "The identified root cause",
  "corrective_action_recommendation": "Recommended corrective action to prevent recurrence"
}}"""

_EXPECTED_KEYS = {"why_1", "why_2", "why_3", "why_4", "why_5", "root_cause", "corrective_action_recommendation"}


def _sync_db_session():
    """Create a synchronous SQLAlchemy session for use in Celery tasks."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    # Convert asyncpg URL → psycopg2 for sync usage
    url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql+psycopg2://")
    engine = create_engine(url, pool_pre_ping=True)
    return Session(engine)


def _parse_json_response(text: str) -> dict:
    """Extract the first JSON object from a model response."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("No JSON object found in model response")
    return json.loads(match.group())


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def generate_five_whys(self, work_order_id: int) -> dict:
    from sqlalchemy import select

    from app.models.five_whys import FiveWhys
    from app.models.work_order import WorkOrder
    from app.services.ai import chat_sync_with_model

    logger.info("five_whys_started", work_order_id=work_order_id)

    try:
        with _sync_db_session() as session:
            wo = session.execute(
                select(WorkOrder).where(WorkOrder.id == work_order_id)
            ).scalar_one_or_none()

            if wo is None:
                logger.warning("five_whys_wo_not_found", work_order_id=work_order_id)
                return {"error": "Work order not found"}

            prompt = _FIVE_WHYS_PROMPT.format(
                wo_id=wo.emaint_wo_id,
                asset_id=wo.asset_id,
                description=wo.description or "N/A",
                corrective_action=wo.corrective_action_raw or "N/A",
                downtime=wo.downtime_minutes or "unknown",
            )

            raw, model_used = chat_sync_with_model(_FIVE_WHYS_SYSTEM, [{"role": "user", "content": prompt}])
            data = _parse_json_response(raw)

            # Keep only expected keys, ignore extras
            safe_data = {k: str(v) for k, v in data.items() if k in _EXPECTED_KEYS}

            # Upsert — one 5 Whys record per work order
            existing = session.execute(
                select(FiveWhys).where(FiveWhys.work_order_id == work_order_id)
            ).scalar_one_or_none()

            if existing:
                for k, v in safe_data.items():
                    setattr(existing, k, v)
                existing.generated_by_model = model_used
                existing.generated_at = datetime.utcnow()
            else:
                fw = FiveWhys(
                    work_order_id=work_order_id,
                    generated_by_model=model_used,
                    generated_at=datetime.utcnow(),
                    **safe_data,
                )
                session.add(fw)

            session.commit()

            logger.info("five_whys_complete", work_order_id=work_order_id, model=model_used)
            return safe_data

    except Exception as exc:
        logger.error("five_whys_failed", work_order_id=work_order_id, error=str(exc))
        raise self.retry(exc=exc)
