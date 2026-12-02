import json
from io import StringIO
from typing import Any

import pytest
from django.core.management import call_command

from apps.observability.models import OperationalIncident


def _simulate(dependency: str, breaches: int, healthy: int) -> dict[str, Any]:
    out = StringIO()
    call_command(
        "observability_incidents",
        dependency=dependency,
        breaches=breaches,
        healthy=healthy,
        stdout=out,
    )
    report: dict[str, Any] = json.loads(out.getvalue())
    return report


@pytest.mark.django_db
def test_incident_command_opens_simulated_dependency() -> None:
    report = _simulate("database", breaches=1, healthy=0)

    assert report == {
        "incident_key": "database",
        "state": "open",
        "breach_streak": 1,
        "healthy_streak": 0,
    }
    row = OperationalIncident.objects.get(incident_key="database")
    assert row.state == OperationalIncident.State.OPEN


@pytest.mark.django_db
def test_incident_command_closes_after_three_healthy() -> None:
    _simulate("database", breaches=1, healthy=0)

    report = _simulate("database", breaches=0, healthy=3)

    assert report["state"] == "closed"
    assert report["healthy_streak"] == 3
    row = OperationalIncident.objects.get(incident_key="database")
    assert row.state == OperationalIncident.State.CLOSED
