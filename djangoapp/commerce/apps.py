# djangoapp/commerce/apps.py
from django.apps import AppConfig


class CommerceConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'djangoapp.commerce'

    def ready(self):
        import djangoapp.commerce.signals  # noqa: F401
