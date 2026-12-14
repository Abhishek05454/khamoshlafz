from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'

    def ready(self):
        from common.image_lifecycle import connect_image_lifecycle
        from .models import User

        connect_image_lifecycle(User, ("profile_image",))
