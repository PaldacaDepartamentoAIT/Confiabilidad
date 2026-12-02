from typing import Any
from unittest import mock

from apps.observability import inventory


def _client() -> tuple[mock.Mock, Any]:
    client = mock.Mock()
    patcher = mock.patch("apps.observability.inventory._redis_client", return_value=client)
    return client, patcher


def test_publish_without_eta_is_listed() -> None:
    client, patcher = _client()
    with patcher:
        inventory._on_publish(headers={"id": "u-1"})

    client.hset.assert_called_once_with(inventory.INVENTORY_KEY, "u-1", inventory.STATE_LISTED)


def test_publish_with_eta_is_scheduled() -> None:
    client, patcher = _client()
    with patcher:
        inventory._on_publish(headers={"id": "u-2", "eta": "2026-12-02T10:00:00+00:00"})

    client.hset.assert_called_once_with(inventory.INVENTORY_KEY, "u-2", inventory.STATE_SCHEDULED)


def test_publish_without_id_is_ignored() -> None:
    client, patcher = _client()
    with patcher:
        inventory._on_publish(headers={})

    client.hset.assert_not_called()


def test_prerun_marks_running() -> None:
    client, patcher = _client()
    with patcher:
        inventory._on_prerun(task_id="u-1")

    client.hset.assert_called_once_with(inventory.INVENTORY_KEY, "u-1", inventory.STATE_RUNNING)


def test_retry_keeps_the_same_entry() -> None:
    client, patcher = _client()
    request = mock.Mock()
    request.id = "u-1"
    with patcher:
        inventory._on_retry(request=request)

    client.hset.assert_called_once_with(inventory.INVENTORY_KEY, "u-1", inventory.STATE_RETRY)


def test_postrun_removes_when_finished() -> None:
    client, patcher = _client()
    with patcher:
        inventory._on_postrun(task_id="u-1", state="SUCCESS")

    client.hdel.assert_called_once_with(inventory.INVENTORY_KEY, "u-1")


def test_postrun_keeps_the_entry_on_retry() -> None:
    client, patcher = _client()
    with patcher:
        inventory._on_postrun(task_id="u-1", state="RETRY")

    client.hset.assert_called_once_with(inventory.INVENTORY_KEY, "u-1", inventory.STATE_RETRY)
    client.hdel.assert_not_called()


def test_revoked_removes() -> None:
    client, patcher = _client()
    request = mock.Mock()
    request.id = "u-1"
    with patcher:
        inventory._on_revoked(request=request)

    client.hdel.assert_called_once_with(inventory.INVENTORY_KEY, "u-1")


def test_unfinished_counts_entries() -> None:
    client, patcher = _client()
    client.hlen.return_value = 4
    with patcher:
        count = inventory.unfinished_count()

    assert count == 4


def test_store_failure_does_not_raise() -> None:
    with mock.patch(
        "apps.observability.inventory._redis_client", side_effect=OSError("redis down")
    ):
        inventory._store("u-1", inventory.STATE_LISTED)
