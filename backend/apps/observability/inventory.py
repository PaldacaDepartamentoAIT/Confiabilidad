import logging
from typing import Any

import redis
from celery.signals import (
    before_task_publish,
    task_postrun,
    task_prerun,
    task_retry,
    task_revoked,
)
from django.conf import settings

logger = logging.getLogger(__name__)

INVENTORY_KEY = "observability:tasks"
_REDIS_TIMEOUT_SECONDS = 1.0

STATE_LISTED = "listed"
STATE_SCHEDULED = "scheduled"
STATE_RUNNING = "running"
STATE_RETRY = "retry"


def _redis_client() -> redis.Redis:
    return redis.Redis.from_url(
        settings.CACHE_URL,
        socket_connect_timeout=_REDIS_TIMEOUT_SECONDS,
        socket_timeout=_REDIS_TIMEOUT_SECONDS,
    )


def _store(task_id: str, state: str) -> None:
    try:
        client = _redis_client()
        client.hset(INVENTORY_KEY, task_id, state)
    except Exception:
        logger.warning("Failed to update the task inventory", exc_info=True)


def _remove(task_id: str) -> None:
    try:
        client = _redis_client()
        client.hdel(INVENTORY_KEY, task_id)
    except Exception:
        logger.warning("Failed to remove a task from the inventory", exc_info=True)


def unfinished_count() -> int:
    """Tareas publicadas y no terminadas: listas, programadas, en ejecución y
    esperando reintento, una entrada por UUID."""
    client = _redis_client()
    try:
        return int(client.hlen(INVENTORY_KEY))
    finally:
        client.close()


def _on_publish(
    sender: str | None = None, headers: dict[str, Any] | None = None, **_kwargs: Any
) -> None:
    if not headers:
        return
    task_id = str(headers.get("id") or "")
    if not task_id:
        return
    state = STATE_SCHEDULED if headers.get("eta") else STATE_LISTED
    _store(task_id, state)


def _on_prerun(task_id: str | None = None, **_kwargs: Any) -> None:
    if task_id:
        _store(str(task_id), STATE_RUNNING)


def _on_retry(request: Any = None, **_kwargs: Any) -> None:
    if request is not None and getattr(request, "id", None):
        _store(str(request.id), STATE_RETRY)


def _on_postrun(task_id: str | None = None, state: str | None = None, **_kwargs: Any) -> None:
    if not task_id:
        return
    if state == "RETRY":
        _store(str(task_id), STATE_RETRY)
        return
    _remove(str(task_id))


def _on_revoked(request: Any = None, **_kwargs: Any) -> None:
    if request is not None and getattr(request, "id", None):
        _remove(str(request.id))


before_task_publish.connect(_on_publish)
task_prerun.connect(_on_prerun)
task_retry.connect(_on_retry)
task_postrun.connect(_on_postrun)
task_revoked.connect(_on_revoked)
