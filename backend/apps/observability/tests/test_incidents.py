import pytest
from django.db import IntegrityError

from apps.observability.models import OperationalIncident


def _open(key: str) -> OperationalIncident:
    return OperationalIncident.objects.create(
        incident_key=key,
        category=OperationalIncident.Category.DEPENDENCY,
        state=OperationalIncident.State.OPEN,
    )


@pytest.mark.django_db
def test_incident_allows_single_open_per_key() -> None:
    _open("database")

    with pytest.raises(IntegrityError):
        _open("database")


@pytest.mark.django_db
def test_incident_allows_new_open_after_close() -> None:
    first = _open("database")
    first.state = OperationalIncident.State.CLOSED
    first.save()

    second = _open("database")

    assert second.state == OperationalIncident.State.OPEN


@pytest.mark.django_db
def test_incident_allows_open_for_distinct_keys() -> None:
    _open("database")
    _open("cache")

    assert OperationalIncident.objects.filter(state=OperationalIncident.State.OPEN).count() == 2
