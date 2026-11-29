import json
import logging
import threading
import time
from datetime import datetime, timezone

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone as django_timezone

logger = logging.getLogger(__name__)

EXCHANGE = "cinemalife.events"
DEAD_LETTER_EXCHANGE = "cinemalife.dlx"
DEAD_LETTER_QUEUE = "cinemalife.dead-letter"
MAX_DELIVERY_ATTEMPTS = 3

_handlers = {}
_registry_lock = threading.Lock()
_dispatcher_started = False
_consumer_started = False


def register_handler(event_type: str, handler):
    if event_type in _handlers:
        raise RuntimeError(f"Duplicate handler for {event_type}")
    _handlers[event_type] = handler


def reset_handlers():
    _handlers.clear()


def publish_event(event_type: str, data: dict, correlation_id=None):
    """Write a business event to the transactional outbox.

    Call inside the same ``transaction.atomic()`` block as the state change.
    The dispatcher publishes pending rows and marks them published; RabbitMQ
    delivery is at least once and consumers deduplicate by event id.
    """
    from .models import OutboxEvent

    if correlation_id is not None and not isinstance(correlation_id, str):
        correlation_id = str(correlation_id)
    return OutboxEvent.objects.create(event_type=event_type, payload=data, correlation_id=correlation_id)


def build_envelope(row) -> dict:
    return {
        "event_id": str(row.id),
        "event_type": row.event_type,
        "occurred_at": row.created_at.isoformat(),
        "version": 1,
        "correlation_id": str(row.correlation_id) if row.correlation_id else None,
        "producer": getattr(settings, "SERVICE_NAME", "cinemalife"),
        "data": row.payload,
    }


def _connect():
    import pika

    parameters = pika.URLParameters(settings.RABBITMQ_URL)
    parameters.heartbeat = 30
    parameters.blocked_connection_timeout = 10
    parameters.socket_timeout = 5
    return pika.BlockingConnection(parameters)


def dispatch_pending(limit: int = 50) -> int:
    """Publish pending outbox rows. Returns the number published."""
    from .models import OutboxEvent

    close_old_connections()
    published = 0
    rows = list(OutboxEvent.objects.filter(published_at__isnull=True).order_by("created_at")[:limit])
    if not rows:
        return 0
    try:
        import pika
    except ImportError:  # pragma: no cover - only when dependencies are missing
        logger.error("pika is not installed; %s outbox events remain pending", len(rows))
        return 0
    try:
        connection = _connect()
    except Exception as exc:
        logger.warning("outbox dispatch skipped: broker unavailable (%s)", exc)
        return 0
    try:
        channel = connection.channel()
        channel.exchange_declare(exchange=EXCHANGE, exchange_type="topic", durable=True)
        channel.confirm_delivery()
        for row in rows:
            envelope = build_envelope(row)
            properties = pika.BasicProperties(
                content_type="application/json",
                delivery_mode=2,
                message_id=str(row.id),
                correlation_id=str(row.correlation_id) if row.correlation_id else None,
                headers={"event_type": row.event_type, "version": 1},
            )
            try:
                channel.basic_publish(
                    exchange=EXCHANGE,
                    routing_key=row.event_type,
                    body=json.dumps(envelope, separators=(",", ":")),
                    properties=properties,
                    mandatory=False,
                )
            except Exception as exc:
                row.attempts += 1
                row.last_error = str(exc)[:1000]
                OutboxEvent.objects.filter(pk=row.pk).update(attempts=row.attempts, last_error=row.last_error)
                logger.warning("outbox publish failed event=%s type=%s error=%s", row.id, row.event_type, exc)
                continue
            OutboxEvent.objects.filter(pk=row.pk).update(published_at=django_timezone.now(), attempts=row.attempts + 1, last_error="")
            published += 1
    finally:
        try:
            connection.close()
        except Exception:
            pass
        close_old_connections()
    return published


def _dispatch_loop():
    while True:
        try:
            dispatch_pending()
        except Exception:  # pragma: no cover - keep the worker alive
            logger.exception("outbox dispatcher crashed; retrying")
        time.sleep(float(getattr(settings, "OUTBOX_POLL_SECONDS", 2)))


def start_background_workers():
    global _dispatcher_started
    with _registry_lock:
        if _dispatcher_started:
            return
        _dispatcher_started = True
    threading.Thread(target=_dispatch_loop, name="clife-outbox", daemon=True).start()
    logger.info("outbox dispatcher started")


def _load_handlers():
    module_path = getattr(settings, "EVENT_HANDLERS", "")
    if not module_path:
        return
    from importlib import import_module

    import_module(module_path)


def _delivery_count(properties) -> int:
    headers = getattr(properties, "headers", None) or {}
    try:
        return int(headers.get("clife-retry-count", 0))
    except (TypeError, ValueError):
        return 0


def _handle_message(channel, method, properties, body):
    from .models import ProcessedEvent

    try:
        envelope = json.loads(body)
        event_id = envelope.get("event_id")
        event_type = envelope.get("event_type")
        handler = _handlers.get(event_type)
        if handler is None:
            logger.debug("no handler for %s; acknowledging", event_type)
            channel.basic_ack(method.delivery_tag)
            return
        close_old_connections()
        with transaction.atomic():
            _, created = ProcessedEvent.objects.get_or_create(event_id=event_id, defaults={"event_type": event_type})
            if not created:
                logger.info("duplicate event ignored event_id=%s type=%s", event_id, event_type)
                channel.basic_ack(method.delivery_tag)
                return
            handler(envelope)
        channel.basic_ack(method.delivery_tag)
        logger.info("handled event type=%s event_id=%s", event_type, event_id)
    except Exception:
        attempts = _delivery_count(properties)
        logger.exception("event handler failed attempts=%s", attempts)
        if attempts + 1 >= MAX_DELIVERY_ATTEMPTS:
            channel.basic_nack(method.delivery_tag, requeue=False)
        else:
            # Republish with an explicit retry counter. RabbitMQ does not add
            # x-death headers when a message is simply requeued, so relying on
            # x-death here would cause an infinite retry loop.
            try:
                import pika

                headers = dict(getattr(properties, "headers", None) or {})
                headers["clife-retry-count"] = attempts + 1
                retry_properties = pika.BasicProperties(
                    content_type=getattr(properties, "content_type", None),
                    content_encoding=getattr(properties, "content_encoding", None),
                    headers=headers,
                    delivery_mode=getattr(properties, "delivery_mode", 2) or 2,
                    priority=getattr(properties, "priority", None),
                    correlation_id=getattr(properties, "correlation_id", None),
                    reply_to=getattr(properties, "reply_to", None),
                    expiration=getattr(properties, "expiration", None),
                    message_id=getattr(properties, "message_id", None),
                    timestamp=getattr(properties, "timestamp", None),
                    type=getattr(properties, "type", None),
                )
                channel.basic_publish(
                    exchange="",
                    routing_key=getattr(method, "routing_key", ""),
                    body=body,
                    properties=retry_properties,
                )
                channel.basic_ack(method.delivery_tag)
                time.sleep(1)
            except Exception:
                logger.exception("could not enqueue retry; returning original delivery")
                channel.basic_nack(method.delivery_tag, requeue=True)


def _consume_loop():
    global _consumer_started
    if _consumer_started:
        return
    _consumer_started = True
    module_path = getattr(settings, "EVENT_HANDLERS", "")
    if not module_path:
        logger.info("no event handlers configured; consumer not started")
        return
    try:
        _load_handlers()
    except Exception:
        logger.exception("could not import EVENT_HANDLERS=%s", getattr(settings, "EVENT_HANDLERS", ""))
        return
    import pika

    queue_name = getattr(settings, "EVENT_QUEUE", f"{settings.SERVICE_NAME}.events")
    routing_keys = getattr(settings, "EVENT_ROUTING_KEYS", ["#"]) or ["#"]
    while True:
        try:
            connection = _connect()
            channel = connection.channel()
            channel.exchange_declare(exchange=EXCHANGE, exchange_type="topic", durable=True)
            channel.exchange_declare(exchange=DEAD_LETTER_EXCHANGE, exchange_type="fanout", durable=True)
            channel.queue_declare(queue=DEAD_LETTER_QUEUE, durable=True)
            channel.queue_bind(queue=DEAD_LETTER_QUEUE, exchange=DEAD_LETTER_EXCHANGE)
            channel.queue_declare(
                queue=queue_name,
                durable=True,
                arguments={"x-dead-letter-exchange": DEAD_LETTER_EXCHANGE},
            )
            for routing_key in routing_keys:
                channel.queue_bind(queue=queue_name, exchange=EXCHANGE, routing_key=routing_key)
            channel.basic_qos(prefetch_count=10)
            logger.info("consuming queue=%s keys=%s", queue_name, routing_keys)
            for method, properties, body in channel.consume(queue_name, inactivity_timeout=1):
                if method is None:
                    close_old_connections()
                    continue
                _handle_message(channel, method, properties, body)
        except pika.exceptions.AMQPConnectionError as exc:
            logger.warning("consumer connection failed: %s; retrying in 5s", exc)
            time.sleep(5)
        except Exception:  # pragma: no cover - keep consuming after unexpected errors
            logger.exception("consumer loop failed; retrying in 5s")
            time.sleep(5)


def start_consumer_thread():
    threading.Thread(target=_consume_loop, name="clife-consumer", daemon=True).start()


EVENT_NAMES = {
    "user_registered": "user.registered",
    "user_updated": "user.updated",
    "event_created": "event.created",
    "event_updated": "event.updated",
    "event_cancelled": "event.cancelled",
    "seats_held": "inventory.seats_held",
    "seats_released": "inventory.seats_released",
    "seats_confirmed": "inventory.seats_confirmed",
    "hold_expired": "inventory.hold_expired",
    "booking_created": "booking.created",
    "booking_confirmed": "booking.confirmed",
    "booking_cancelled": "booking.cancelled",
    "booking_expired": "booking.expired",
    "payment_initiated": "payment.initiated",
    "payment_succeeded": "payment.succeeded",
    "payment_failed": "payment.failed",
    "payment_refunded": "payment.refunded",
    "ticket_issued": "ticket.issued",
    "ticket_used": "ticket.used",
    "ticket_cancelled": "ticket.cancelled",
}
