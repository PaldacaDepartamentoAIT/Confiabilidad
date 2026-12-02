import json
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.observability import availability


class Command(BaseCommand):
    help = "Report monthly availability of the monitored service."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--month",
            help="Month to report as YYYY-MM. Defaults to the current UTC month.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        raw: str | None = options.get("month")
        resolved = availability.resolve_month(raw)
        if resolved is None:
            raise CommandError("Invalid month. Use the YYYY-MM format.")
        result = availability.monthly_availability(*resolved)
        self.stdout.write(json.dumps(availability.payload(result)))
