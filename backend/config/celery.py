import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = Celery("cmbackend")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.conf.task_acks_late = True
app.conf.task_reject_on_worker_lost = True
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "relay-outbox-events": {
        "task": "apps.core.outbox.relay_pending_outbox_events",
        "schedule": 5.0,
    },
}
