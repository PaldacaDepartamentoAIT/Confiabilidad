import json
from unittest import mock

import pytest

from apps.observability import recipients
from apps.observability.journal import Journal
from apps.observability.models import OperationalRecipient


@pytest.fixture
def journal(tmp_path: object) -> Journal:
    return Journal(str(tmp_path) + "/journal.sqlite3")


@pytest.mark.django_db
def test_recipients_come_from_database_and_refresh_local_copy(journal: Journal) -> None:
    OperationalRecipient.objects.create(email="ops@example.com")
    OperationalRecipient.objects.create(email="root@example.com")

    result = recipients.current_recipients(journal)

    assert result == ["ops@example.com", "root@example.com"]
    assert journal.load_recipients() == ["ops@example.com", "root@example.com"]


@pytest.mark.django_db
def test_recipients_fall_back_to_redis_when_database_fails(journal: Journal) -> None:
    client = mock.Mock()
    client.get.return_value = json.dumps(["redis@example.com"]).encode()
    with (
        mock.patch("apps.observability.recipients.from_database", side_effect=OSError("db down")),
        mock.patch("apps.observability.recipients._redis_client", return_value=client),
    ):
        result = recipients.current_recipients(journal)

    assert result == ["redis@example.com"]


@pytest.mark.django_db
def test_recipients_fall_back_to_journal_when_redis_fails(journal: Journal) -> None:
    journal.save_recipients(["local@example.com"])
    with (
        mock.patch("apps.observability.recipients.from_database", side_effect=OSError("db down")),
        mock.patch(
            "apps.observability.recipients._redis_client", side_effect=OSError("redis down")
        ),
    ):
        result = recipients.current_recipients(journal)

    assert result == ["local@example.com"]


@pytest.mark.django_db
def test_recipients_bootstrap_from_environment_as_last_resort(
    journal: Journal, settings: object
) -> None:
    settings.MAINTENANCE_ALERT_EMAILS = ["Bootstrap@Example.com"]  # type: ignore[attr-defined]
    with (
        mock.patch("apps.observability.recipients.from_database", side_effect=OSError("db down")),
        mock.patch(
            "apps.observability.recipients._redis_client", side_effect=OSError("redis down")
        ),
    ):
        result = recipients.current_recipients(journal)

    assert result == ["bootstrap@example.com"]


@pytest.mark.django_db
def test_recipient_changes_update_the_redis_copy() -> None:
    client = mock.Mock()
    with mock.patch("apps.observability.recipients._redis_client", return_value=client):
        recipients.update_redis_copy(["ops@example.com"])

    client.set.assert_called_once_with(recipients._REDIS_KEY, json.dumps(["ops@example.com"]))
