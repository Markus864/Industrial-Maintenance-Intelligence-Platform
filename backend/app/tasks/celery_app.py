from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "imip",
    broker=settings.resolved_celery_broker_url,
    backend=settings.resolved_celery_result_backend,
    include=[
        "app.tasks.five_whys",   # Phase 3 — auto-generated RCA
        "app.tasks.doc_index",   # Phase 3 — pgvector embedding
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)
