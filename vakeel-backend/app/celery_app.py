"""Celery application instance.

Scaffolding only — no tasks are registered yet. Gives the worker container
(`celery -A app.celery_app worker`) a real entrypoint to boot against Redis,
ready for ingestion/evals to move to async tasks later.
"""

from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "vakeel",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)
