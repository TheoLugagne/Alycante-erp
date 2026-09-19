from django.apps import AppConfig


class ApiConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "api"
    verbose_name = "Alycante API"

    def ready(self) -> None:
        # Register the env provider only. Full ORM bootstrap (schema sync,
        # addon load) is deferred until the first request so ``runserver`` can
        # bind port 8000 immediately. See ``api.alycante.get_base_env``.
        import api.alycante  # noqa: F401
