from datetime import datetime
from unittest import mock
from zoneinfo import ZoneInfo

from django.conf import settings

from apps.observability import metrics

UTC = ZoneInfo("UTC")
_NOW = datetime(2026, 12, 1, 10, 4, tzinfo=UTC)


def _key(minute: str, suffix: str) -> str:
    return f"observability:metrics:{minute}:{suffix}"


def _client_with(
    values: dict[str, bytes] | None = None, lists: dict[str, list[bytes]] | None = None
) -> mock.Mock:
    client = mock.Mock()
    client.get.side_effect = lambda key: (values or {}).get(key)
    client.lrange.side_effect = lambda key, start, end: (lists or {}).get(key, [])
    return client


def test_window_minutes_spans_five_minutes() -> None:
    window = metrics.window_minutes(_NOW)

    assert window == [
        "2026-12-01T10:04",
        "2026-12-01T10:03",
        "2026-12-01T10:02",
        "2026-12-01T10:01",
        "2026-12-01T10:00",
    ]


def test_error_rate_aggregates_the_window() -> None:
    values = {
        _key("2026-12-01T10:04", "total"): b"10",
        _key("2026-12-01T10:04", "errors"): b"1",
        _key("2026-12-01T10:03", "total"): b"20",
        _key("2026-12-01T10:03", "errors"): b"2",
        _key("2026-12-01T10:02", "total"): b"30",
        _key("2026-12-01T10:02", "errors"): b"3",
    }
    client = _client_with(values)
    with mock.patch("apps.observability.metrics._redis_client", return_value=client):
        result = metrics.error_rate(_NOW)

    assert result == (60, 6, 0.1)


def test_error_rate_without_data_is_unknown() -> None:
    client = _client_with()
    with mock.patch("apps.observability.metrics._redis_client", return_value=client):
        result = metrics.error_rate(_NOW)

    assert result is None


def test_auth_p95_uses_nearest_rank_over_all_samples() -> None:
    samples = [f"{value / 100:.2f}".encode() for value in range(1, 21)]
    lists = {
        _key("2026-12-01T10:04", "auth"): samples[:12],
        _key("2026-12-01T10:03", "auth"): samples[12:],
    }
    client = _client_with(lists=lists)
    with mock.patch("apps.observability.metrics._redis_client", return_value=client):
        result = metrics.auth_p95(_NOW)

    assert result is not None
    samples_count, p95 = result
    assert samples_count == 20
    # Rango más próximo: ceil(0,95 × 20) = 19 → el 19.º valor, no el máximo.
    assert p95 == 0.19


def test_auth_p95_without_samples_is_unknown() -> None:
    client = _client_with()
    with mock.patch("apps.observability.metrics._redis_client", return_value=client):
        result = metrics.auth_p95(_NOW)

    assert result is None


def test_middleware_is_registered() -> None:
    assert "apps.observability.middleware.MetricsMiddleware" in settings.MIDDLEWARE
