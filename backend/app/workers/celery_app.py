"""The Celery application: connects the worker to its job queue (Redis)."""

from celery import Celery

from app.core.config import get_settings

celery_app = Celery(
    "knowledge_bot",
    broker=get_settings().celery_broker_url,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    task_default_queue="documents",
    task_acks_late=True,  # confirm a job only AFTER finishing it, so a crash doesn't lose it
    task_reject_on_worker_lost=True,  # a job whose worker died goes back in line
    worker_prefetch_multiplier=1,  # take one job at a time (document jobs can be slow)
    broker_connection_retry_on_startup=True,
)
