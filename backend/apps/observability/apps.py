from django.apps import AppConfig


class ObservabilityConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.observability"

    def ready(self) -> None:
        # Conecta las señales Celery del inventario de tareas en cada proceso.
        from apps.observability import inventory  # noqa: F401
