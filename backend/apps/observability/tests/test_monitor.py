import email.message
import urllib.error
from unittest import mock

import pytest

from apps.observability.journal import Journal
from apps.observability.models import HealthCheckResult
from apps.observability.monitor import probe_status, run_check, sync_to_postgres


def test_probe_status_returns_available_on_200() -> None:
    with mock.patch("urllib.request.urlopen") as urlopen:
        urlopen.return_value.__enter__.return_value.status = 200
        urlopen.return_value.__enter__.return_value.read.return_value = (
            b'{"status":"available","dependencies":{"database":"up","cache":"up","queue":"up"}}'
        )
        result = probe_status("http://test/status", "token")

    assert result["available"] is True
    assert result["http_status"] == 200
    assert result["database_status"] == "up"


def test_probe_status_returns_unavailable_on_503() -> None:
    error = urllib.error.HTTPError(
        url="http://test/status",
        code=503,
        msg="Service Unavailable",
        hdrs=email.message.Message(),
        fp=None,
    )
    error.read = lambda: b'{"status":"unavailable","dependencies":{"database":"down"}}'
    with mock.patch("urllib.request.urlopen", side_effect=error):
        result = probe_status("http://test/status", "token")

    assert result["available"] is False
    assert result["http_status"] == 503
    assert result["database_status"] == "down"
    assert result["failure_kind"] == "http_error"


def test_probe_status_returns_unknown_on_network_error() -> None:
    with mock.patch("urllib.request.urlopen", side_effect=OSError("connection refused")):
        result = probe_status("http://test/status", "token")

    assert result["available"] is False
    assert result["http_status"] is None
    assert result["database_status"] == "unknown"


@pytest.mark.django_db
def test_run_check_records_in_journal(tmp_path: object) -> None:
    journal = Journal(str(tmp_path) + "/journal.sqlite3")
    with mock.patch("apps.observability.monitor.probe_status") as probe:
        probe.return_value = {
            "http_status": 200,
            "available": True,
            "database_status": "up",
            "cache_status": "up",
            "queue_status": "up",
        }
        run_check(journal, "http://test/status", "token")

    entries = journal.unsynced()
    journal.close()

    assert len(entries) == 1
    assert entries[0]["http_status"] == 200


@pytest.mark.django_db
def test_sync_to_postgres_creates_health_check(tmp_path: object) -> None:
    journal = Journal(str(tmp_path) + "/journal.sqlite3")
    journal.record(
        slot="2026-12-01T00:00:00+00:00",
        http_status=200,
        available=True,
        database_status="up",
        cache_status="up",
        queue_status="up",
    )

    synced = sync_to_postgres(journal)

    assert synced == 1
    assert HealthCheckResult.objects.filter(slot="2026-12-01T00:00:00+00:00").exists()
    assert journal.unsynced() == []
    journal.close()


@pytest.mark.django_db
def test_sync_to_postgres_survives_database_error(tmp_path: object) -> None:
    journal = Journal(str(tmp_path) + "/journal.sqlite3")
    journal.record(
        slot="2026-12-01T00:01:00+00:00",
        http_status=None,
        available=False,
        database_status="unknown",
        cache_status="unknown",
        queue_status="unknown",
    )

    with mock.patch(
        "apps.observability.models.HealthCheckResult.objects.update_or_create",
        side_effect=OSError("db down"),
    ):
        synced = sync_to_postgres(journal)

    assert synced == 0
    assert len(journal.unsynced()) == 1
    journal.close()
