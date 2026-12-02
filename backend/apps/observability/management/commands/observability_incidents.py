import json
from typing import Any

from django.core.management.base import BaseCommand

from apps.observability import engine
from apps.observability.models import OperationalIncident

_DEPENDENCY_CHOICES = ("database", "cache", "queue")


class Command(BaseCommand):
    help = "Simulate dependency incidents through the same engine as the monitor."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--dependency",
            required=True,
            choices=_DEPENDENCY_CHOICES,
            help="Dependency key to simulate.",
        )
        parser.add_argument(
            "--breaches", type=int, default=1, help="Breach evaluations to simulate first."
        )
        parser.add_argument(
            "--healthy",
            type=int,
            default=3,
            help="Healthy evaluations to simulate after the breaches.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        key: str = options["dependency"]
        breaches: int = options["breaches"]
        healthy: int = options["healthy"]
        for _ in range(breaches):
            engine.register_evaluation(key, engine.BREACH, {"simulated": True})
        for _ in range(healthy):
            engine.register_evaluation(key, engine.HEALTHY, {"simulated": True})

        row = OperationalIncident.objects.filter(incident_key=key).first()
        report = {
            "incident_key": key,
            "state": row.state if row is not None else None,
            "breach_streak": row.breach_streak if row is not None else 0,
            "healthy_streak": row.healthy_streak if row is not None else 0,
        }
        self.stdout.write(json.dumps(report))
