from django.apps import AppConfig


class ChatConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'chat'

    def ready(self):
        """
        Ensure the 'general' room exists after migrations have run.
        Uses post_migrate signal so it only fires when the DB is ready.
        """
        from django.db.models.signals import post_migrate
        post_migrate.connect(_seed_general_room, sender=self)


def _seed_general_room(sender, **kwargs):
    try:
        from chat.models import Room
        Room.objects.get_or_create(slug='general', defaults={'name': 'general'})
    except Exception:
        pass  # Table may not exist yet on first migrate run
