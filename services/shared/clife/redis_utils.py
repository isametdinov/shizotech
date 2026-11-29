import logging
import uuid

from django.conf import settings

logger = logging.getLogger(__name__)

try:  # Redis is optional so local tests never require a server.
    import redis
except ImportError:  # pragma: no cover
    redis = None


def _client():
    url = getattr(settings, "REDIS_URL", "")
    if not url or redis is None:
        return None
    try:
        return redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1, decode_responses=True)
    except Exception:
        return None


def acquire_seat_locks(event_id, seat_ids, ttl_seconds=600):
    """Fast, best-effort seat locks in Redis.

    PostgreSQL row locks and the seat hold rows remain the source of truth.
    Redis only rejects obvious contention early and reduces database load; an
    unavailable or partially acquired lock set never weakens correctness.
    """
    client = _client()
    if client is None:
        return None
    token = uuid.uuid4().hex
    acquired = []
    try:
        for seat_id in seat_ids:
            key = f"seatlock:{event_id}:{seat_id}"
            if client.set(key, token, nx=True, ex=ttl_seconds):
                acquired.append(key)
            else:
                release_seat_locks(acquired, token)
                return None
        return {"token": token, "keys": acquired}
    except Exception as exc:
        logger.warning("redis seat locking unavailable: %s", exc)
        release_seat_locks(acquired, token)
        return None


def release_seat_locks(keys, token):
    if not keys:
        return
    client = _client()
    if client is None:
        return
    try:
        for key in keys:
            current = client.get(key)
            if current == token:
                client.delete(key)
    except Exception as exc:
        logger.warning("redis lock release failed: %s", exc)


def extend_lock_ttl(keys, ttl_seconds):
    client = _client()
    if client is None or not keys:
        return
    try:
        for key in keys:
            client.expire(key, ttl_seconds)
    except Exception:
        pass


def cache_delete(pattern: str):
    client = _client()
    if client is None:
        return
    try:
        for key in client.scan_iter(match=pattern):
            client.delete(key)
    except Exception:
        pass


def ping() -> bool:
    client = _client()
    if client is None:
        return False
    try:
        return bool(client.ping())
    except Exception:
        return False
