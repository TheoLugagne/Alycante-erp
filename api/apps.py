from django.apps import AppConfig


class ApiConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "api"
    verbose_name = "Alycante API"

    def ready(self) -> None:
        from api.alycante import get_env

        get_env()
