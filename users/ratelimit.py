"""Small cache-backed rate limiter for the login, signup and password reset forms.

The counter lives in Django's cache (LocMemCache by default): it is per process,
so with several worker processes each one counts on its own and a restart clears
it. For production point CACHES at a shared cache (Redis / Memcached).
"""
from django.core.cache import cache
from django.http import HttpResponse
from django.template.loader import render_to_string

# path -> (max attempts, window in seconds)
LIMITS = {
    "/accounts/login/": (10, 300),
    "/accounts/signup/": (10, 300),
    "/accounts/password_reset/": (5, 600),
    "/admin/login/": (10, 300),
}

# A 302 on these means the form succeeded, so the counter is cleared.
CLEAR_ON_SUCCESS = {"/accounts/login/", "/accounts/signup/", "/admin/login/"}

RATE_LIMIT_ENABLED = True


def _client_ip(request):
    # REMOTE_ADDR only: X-Forwarded-For can be spoofed by the client.
    return request.META.get("REMOTE_ADDR", "unknown")


class RateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        rule = LIMITS.get(request.path) if request.method == "POST" else None
        if not rule or not RATE_LIMIT_ENABLED:
            return self.get_response(request)

        limit, window = rule
        key = "ratelimit:%s:%s" % (request.path, _client_ip(request))

        if cache.add(key, 1, window):
            count = 1
        else:
            try:
                count = cache.incr(key)
            except ValueError:          # expired between add and incr
                cache.set(key, 1, window)
                count = 1

        if count > limit:
            html = render_to_string("429.html", {"retry_after": window})
            response = HttpResponse(html, status=429)
            response["Retry-After"] = str(window)
            return response

        response = self.get_response(request)
        if request.path in CLEAR_ON_SUCCESS and response.status_code in (301, 302):
            cache.delete(key)          # a real login/signup succeeded
        return response
