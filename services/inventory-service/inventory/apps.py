import logging
import os
import sys
import threading
import time

from django.apps import AppConfig

logger = logging.getLogger(__name__)


class InventoryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "inventory"

    def ready(self):
        if os.environ.get("CLIFE_BACKGROUND_THREADS", "false").lower() != "true":
            return
        if "runserver" in sys.argv and os.environ.get("RUN_MAIN") != "true":
            return
        interval = int(os.environ.get("HOLD_EXPIRY_INTERVAL", "15"))
        threading.Thread(target=self._expiry_loop, args=(interval,), name="inventory-hold-expiry", daemon=True).start()

    @staticmethod
    def _expiry_loop(interval):
        from django.db import close_old_connections

        from .holds import expire_holds

        while True:
            try:
                close_old_connections()
                expired = expire_holds()
                if expired:
                    logger.info("expired %s seat holds", expired)
            except Exception:
                logger.exception("hold expiry sweep failed")
            time.sleep(interval)
