import time
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.observability.journal import Journal
from apps.observability.monitor import run_check, sync_to_postgres

CHECK_INTERVAL_SECONDS = 60


class Command(BaseCommand):
    help = "Run the independent observability monitor."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--once", action="store_true", help="Run a single check and exit.")

    def handle(self, *args: Any, **options: Any) -> None:
        once = bool(options.get("once", False))
        journal = Journal(str(settings.OBSERVABILITY_JOURNAL_PATH))
        url = str(settings.OBSERVABILITY_HEALTH_URL)
        token = str(settings.OBSERVABILITY_MONITOR_TOKEN)
        try:
            while True:
                result = run_check(journal, url, token)
                synced = sync_to_postgres(journal)
                self.stdout.write(
                    f"available={result['available']} "
                    f"http={result['http_status']} "
                    f"synced={synced}"
                )
                if once:
                    break
                time.sleep(CHECK_INTERVAL_SECONDS)
        finally:
            journal.close()
