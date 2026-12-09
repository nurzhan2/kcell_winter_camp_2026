from django.apps import AppConfig


class OpsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ops"
    verbose_name = "Наблюдаемость и версии"

    def ready(self):
        from ops import signals  # noqa: F401
