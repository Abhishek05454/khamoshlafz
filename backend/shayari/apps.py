from django.apps import AppConfig


class ShayariConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shayari'

    def ready(self):
        from common.image_lifecycle import connect_image_lifecycle
        from .models import Shayari

        connect_image_lifecycle(Shayari, ("featured_image",))
