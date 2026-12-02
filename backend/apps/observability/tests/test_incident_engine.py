import pytest

from apps.observability import engine
from apps.observability.models import OperationalIncident


def _open_exists(key: str) -> bool:
    return OperationalIncident.objects.filter(
        incident_key=key, state=OperationalIncident.State.OPEN
    ).exists()


@pytest.mark.django_db
def test_engine_opens_dependency_on_first_breach() -> None:
    outcome = engine.register_evaluation("database", engine.BREACH, {"status": "down"})

    row = OperationalIncident.objects.get(incident_key="database")
    assert outcome == engine.OPENED
    assert row.state == OperationalIncident.State.OPEN
    assert row.opened_at is not None
    assert row.breach_streak == 1
    assert row.last_value == {"status": "down"}


@pytest.mark.django_db
def test_engine_opens_metric_after_five_breaches() -> None:
    for _ in range(4):
        engine.register_evaluation("api_error_rate", engine.BREACH)
    assert not _open_exists("api_error_rate")

    outcome = engine.register_evaluation("api_error_rate", engine.BREACH)

    row = OperationalIncident.objects.get(incident_key="api_error_rate")
    assert outcome == engine.OPENED
    assert row.breach_streak == 5


@pytest.mark.django_db
def test_engine_opens_task_backlog_after_ten_breaches() -> None:
    for _ in range(9):
        engine.register_evaluation("task_backlog", engine.BREACH)
    assert not _open_exists("task_backlog")

    outcome = engine.register_evaluation("task_backlog", engine.BREACH)

    row = OperationalIncident.objects.get(incident_key="task_backlog")
    assert outcome == engine.OPENED
    assert row.breach_streak == 10


@pytest.mark.django_db
def test_engine_closes_after_three_consecutive_healthy() -> None:
    engine.register_evaluation("database", engine.BREACH)

    assert engine.register_evaluation("database", engine.HEALTHY) == engine.UPDATED
    assert engine.register_evaluation("database", engine.HEALTHY) == engine.UPDATED
    assert engine.register_evaluation("database", engine.HEALTHY) == engine.CLOSED

    row = OperationalIncident.objects.get(incident_key="database")
    assert row.state == OperationalIncident.State.CLOSED
    assert row.closed_at is not None


@pytest.mark.django_db
def test_engine_unknown_breaks_breach_streak() -> None:
    for _ in range(4):
        engine.register_evaluation("api_error_rate", engine.BREACH)

    assert engine.register_evaluation("api_error_rate", engine.UNKNOWN) == engine.UPDATED

    for _ in range(4):
        engine.register_evaluation("api_error_rate", engine.BREACH)
    assert not _open_exists("api_error_rate")


@pytest.mark.django_db
def test_engine_unknown_does_not_advance_recovery() -> None:
    engine.register_evaluation("database", engine.BREACH)
    engine.register_evaluation("database", engine.HEALTHY)
    engine.register_evaluation("database", engine.HEALTHY)

    assert engine.register_evaluation("database", engine.UNKNOWN) == engine.UPDATED
    assert engine.register_evaluation("database", engine.HEALTHY) == engine.CLOSED


@pytest.mark.django_db
def test_engine_deduplicates_while_open() -> None:
    engine.register_evaluation("database", engine.BREACH)
    engine.register_evaluation("database", engine.BREACH)
    engine.register_evaluation("database", engine.BREACH)

    row = OperationalIncident.objects.get(incident_key="database")
    assert row.breach_streak == 3


@pytest.mark.django_db
def test_engine_healthy_breaks_breach_streak_before_opening() -> None:
    for _ in range(4):
        engine.register_evaluation("api_error_rate", engine.BREACH)
    engine.register_evaluation("api_error_rate", engine.HEALTHY)
    engine.register_evaluation("api_error_rate", engine.BREACH)

    assert not _open_exists("api_error_rate")
