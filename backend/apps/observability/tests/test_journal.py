import sqlite3

import pytest

from apps.observability.journal import Journal


@pytest.fixture
def journal(tmp_path: object) -> Journal:
    return Journal(str(tmp_path) + "/journal.sqlite3")


def test_journal_creates_file(journal: Journal) -> None:
    assert journal._path.exists()


def test_journal_records_and_retrieves(journal: Journal) -> None:
    journal.record(
        slot="2026-12-01T00:00:00+00:00",
        http_status=200,
        available=True,
        database_status="up",
        cache_status="up",
        queue_status="up",
    )

    entries = journal.unsynced()

    assert len(entries) == 1
    assert entries[0]["slot"] == "2026-12-01T00:00:00+00:00"
    assert entries[0]["http_status"] == 200
    assert entries[0]["available"] == 1
    assert entries[0]["database_status"] == "up"


def test_journal_marks_synced(journal: Journal) -> None:
    journal.record(
        slot="2026-12-01T00:01:00+00:00",
        http_status=503,
        available=False,
        database_status="down",
        cache_status="up",
        queue_status="up",
    )
    entries = journal.unsynced()
    journal.mark_synced([entries[0]["journal_id"]])

    assert journal.unsynced() == []


def test_journal_survives_reopen(journal: Journal) -> None:
    journal.record(
        slot="2026-12-01T00:02:00+00:00",
        http_status=200,
        available=True,
        database_status="up",
        cache_status="up",
        queue_status="up",
    )
    path = str(journal._path)
    journal.close()

    reopened = Journal(path)
    entries = reopened.unsynced()
    reopened.close()

    assert len(entries) == 1
    assert entries[0]["slot"] == "2026-12-01T00:02:00+00:00"
