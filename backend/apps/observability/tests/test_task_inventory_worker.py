from collections.abc import Iterator
from time import sleep
from typing import Any

import pytest
from celery.contrib.testing.worker import start_worker

from apps.core.tasks import record_ping
from apps.observability import inventory
from config.celery import app as celery_app


@pytest.fixture
def celery_worker() -> Iterator[None]:
    # Worker Celery real (broker Redis) para ejercitar el camino broker->worker.
    with start_worker(celery_app, perform_ping_check=False, shutdown_timeout=20):
        yield


def _items() -> dict[bytes | str, bytes | str]:
    client = inventory._redis_client()
    try:
        raw: dict[bytes | str, bytes | str] = client.hgetall(inventory.INVENTORY_KEY)
        return raw
    finally:
        client.close()


def _wait_until_gone(task_id: str, attempts: int = 40) -> bool:
    for _ in range(attempts):
        if task_id.encode() not in _items():
            return True
        sleep(0.5)
    return False


@pytest.mark.django_db(transaction=True)
def test_each_published_instance_counts_once(celery_worker: None) -> None:
    result: Any = record_ping.apply_async(args=("inventory",), countdown=3)

    items = _items()
    assert items.get(result.id.encode()) == inventory.STATE_SCHEDULED.encode()

    assert result.get(timeout=20) is not None
    assert _wait_until_gone(result.id)
