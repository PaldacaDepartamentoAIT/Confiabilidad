import pytest
from django.db import IntegrityError
from django.utils import timezone

from apps.observability.models import HealthCheckResult


@pytest.mark.django_db
def test_health_check_slot_is_unique() -> None:
    slot = timezone.now().replace(second=0, microsecond=0)
    HealthCheckResult.objects.create(slot=slot, available=True)

    with pytest.raises(IntegrityError):
        HealthCheckResult.objects.create(slot=slot, available=False)


@pytest.mark.django_db
def test_health_check_defaults_to_unknown_and_unavailable() -> None:
    result = HealthCheckResult.objects.create(
        slot=timezone.now().replace(second=0, microsecond=0)
    )

    assert result.available is False
    assert result.database_status == HealthCheckResult.DependencyStatus.UNKNOWN
    assert result.cache_status == HealthCheckResult.DependencyStatus.UNKNOWN
    assert result.queue_status == HealthCheckResult.DependencyStatus.UNKNOWN
    assert result.failure_kind == ""
