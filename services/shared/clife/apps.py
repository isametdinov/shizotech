import logging
import os
import sys
import threading
import time

from django.apps import AppConfig

logger = logging.getLogger(__name__)


def _may_start_background_threads() -> bool:
    if os.environ.get("CLIFE_BACKGROUND_THREADS", "false").lower() != "true":
        return False
    # Django's autoreloader starts the app twice. Only the child process should
    # open broker connections and run outbox/consumer loops.
    if "runserver" in sys.argv and os.environ.get("RUN_MAIN") != "true":
        return False
    return True


class ClifeConfig(AppConfig):
    name = "clife"
    verbose_name = "CinemaLife shared platform"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        if not _may_start_background_threads():
            return
        # Importing here avoids touching pika during management commands such as
        # migrate, where the broker may not be available yet.
        from . import events

        events.start_background_workers()

        def start_consumers():
            time.sleep(2)
            try:
                events.start_consumer_thread()
            except Exception:  # pragma: no cover - defensive startup guard
                logger.exception("Could not start the RabbitMQ consumer thread")

        threading.Thread(target=start_consumers, name="clife-consumer-start", daemon=True).start()
