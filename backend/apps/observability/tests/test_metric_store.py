from contextlib import AbstractContextManager
from datetime import datetime
from typing import Any
from unittest import mock
from zoneinfo import ZoneInfo

from apps.observability import metrics

UTC = ZoneInfo("UTC")


def _patched_client() -> tuple[mock.Mock, AbstractContextManager[Any]]:
    client = mock.Mock()
    patcher: AbstractContextManager[Any] = mock.patch(
        "apps.observability.metrics._redis_client", return_value=client
    )
    return client, patcher


def test_record_request_counts_total_only_when_no_error() -> None:
    client, patcher = _patched_client()
    with patcher:
        metrics.record_request("2026-12-01T10:00", is_error=False)

    assert client.incr.call_count == 1
    client.incr.assert_called_once_with("observability:metrics:2026-12-01T10:00:total")
    assert client.expire.call_count == 1
    client.expire.assert_called_once_with(
        "observability:metrics:2026-12-01T10:00:total", metrics._SERIES_TTL_SECONDS
    )


def test_record_request_counts_total_and_error() -> None:
    client, patcher = _patched_client()
    with patcher:
        metrics.record_request("2026-12-01T10:00", is_error=True)

    assert client.incr.call_count == 2
    client.incr.assert_any_call("observability:metrics:2026-12-01T10:00:total")
    client.incr.assert_any_call("observability:metrics:2026-12-01T10:00:errors")
    assert client.expire.call_count == 2


def test_record_auth_latency_appends_sample_with_ttl() -> None:
    client, patcher = _patched_client()
    with patcher:
        metrics.record_auth_latency("2026-12-01T10:00", 1.25)

    client.rpush.assert_called_once_with("observability:metrics:2026-12-01T10:00:auth", 1.25)
    client.expire.assert_called_once_with(
        "observability:metrics:2026-12-01T10:00:auth", metrics._SERIES_TTL_SECONDS
    )


def test_current_minute_normalizes_to_utc() -> None:
    madrid = ZoneInfo("Europe/Madrid")

    minute = metrics.current_minute(datetime(2026, 12, 1, 12, 0, tzinfo=madrid))

    assert minute == "2026-12-01T11:00"
