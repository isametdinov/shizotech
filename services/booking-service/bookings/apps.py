import logging
import os
import sys
import threading
import time

from django.apps import AppConfig

logger = logging.getLogger(__name__)


class BookingsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "bookings"

    def ready(self):
        if os.environ.get("CLIFE_BACKGROUND_THREADS", "false").lower() != "true":
            return
        if "runserver" in sys.argv and os.environ.get("RUN_MAIN") != "true":
            return
        interval = int(os.environ.get("BOOKING_EXPIRY_INTERVAL", "20"))
        threading.Thread(target=self._expiry_loop, args=(interval,), name="booking-expiry", daemon=True).start()

    @staticmethod
    def _expiry_loop(interval):
        from django.db import close_old_connections

        from .services import expire_pending_bookings

        while True:
            try:
                close_old_connections()
                expired = expire_pending_bookings()
                if expired:
                    logger.info("expired %s pending bookings", expired)
            except Exception:
                logger.exception("booking expiry sweep failed")
            time.sleep(interval)
