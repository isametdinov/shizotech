from django.core.cache import cache

VERSION_KEY = "events:catalog:version"


def catalog_version() -> int:
    try:
        return int(cache.get(VERSION_KEY, 1))
    except (TypeError, ValueError):
        return 1


def catalog_cache_key(request) -> str:
    params = sorted((key, value) for key, value in request.query_params.items() if key != "page")
    suffix = "&".join(f"{key}={value}" for key, value in params)
    return f"events:catalog:v{catalog_version()}:{request.get_full_path().split('?')[0]}:{suffix}"


def invalidate_catalog():
    """Bump the catalog version so cached list responses stop being served."""
    try:
        cache.incr(VERSION_KEY)
    except ValueError:
        cache.set(VERSION_KEY, 2, None)
    except Exception:
        # Cache outages must never fail a write; the next read is simply fresh.
        pass
