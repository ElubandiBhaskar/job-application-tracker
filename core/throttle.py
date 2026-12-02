"""
A small rate limit for login and registration, so a password can't be guessed by brute force.

It counts requests per client address in Django's cache. The default cache lives inside one
process, so with several gunicorn workers each worker keeps its own count; point CACHES at
Memcached or Redis if you need one strict shared limit.
"""
from django.conf import settings
from django.core.cache import cache

from .api import ApiError


def client_address(request):
    return request.META.get("REMOTE_ADDR", "unknown")


def check(request, scope="auth"):
    limit, window = settings.AUTH_THROTTLE
    key = f"throttle:{scope}:{client_address(request)}"
    cache.add(key, 0, window)
    try:
        hits = cache.incr(key)
    except ValueError:  # the key expired between add() and incr()
        cache.set(key, 1, window)
        hits = 1
    if hits > limit:
        raise ApiError(429, "Too many attempts. Please wait a minute and try again.")
