from django.apps import AppConfig


class CommunicationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.communication"
    label = "communication"

    def ready(self) -> None:
        from apps.communication.services import register_communication_outbox_handlers

        register_communication_outbox_handlers()
