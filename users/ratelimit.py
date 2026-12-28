"""Cache-backed rate limiting for login, signup and password reset.

Counters live in Django's cache (LocMemCache by default): per worker process,
cleared on a restart. Point CACHES at Redis / Memcached to share them.

The client IP is REMOTE_ADDR only — X-Forwarded-For and friends are set by the
client and can be spoofed. If you put the app behind a proxy you trust, read the
real address there (for example a small middleware that takes the last hop of
X-Forwarded-For) rather than trusting the header here.
"""
from django.core.cache import cache
from django.http import HttpResponse
from django.template.loader import render_to_string

LOGIN_PATHS = ("/accounts/login/", "/admin/login/")
SIGNUP_PATH = "/accounts/signup/"
PASSWORD_RESET_PATH = "/accounts/password_reset/"

# failed logins, per (username + IP)
LOGIN_USER_LIMIT = (5, 900)        # 5 failed tries in 15 minutes
# failed logins, per IP — higher, and a successful login does NOT reset it
LOGIN_IP_LIMIT = (25, 900)         # 25 failed tries in 15 minutes from one IP
# a whole class can sign up from one Wi-Fi
SIGNUP_IP_LIMIT = (30, 3600)       # 30 signups in an hour from one IP
PASSWORD_RESET_IP_LIMIT = (10, 3600)

RATE_LIMIT_ENABLED = True


def _client_ip(request):
    return request.META.get("REMOTE_ADDR", "unknown")


def _too_many(window, request=None):
    html = render_to_string("429.html", {"retry_after": window}, request=request)
    response = HttpResponse(html, status=429)
    response["Retry-After"] = str(window)
    return response


def _hit(key, window):
    """Count one attempt; return the new count."""
    if cache.add(key, 1, window):
        return 1
    try:
        return cache.incr(key)
    except ValueError:              # expired between add and incr
        cache.set(key, 1, window)
        return 1


def _count(key):
    return cache.get(key, 0) or 0


class RateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not RATE_LIMIT_ENABLED or request.method != "POST":
            return self.get_response(request)

        ip = _client_ip(request)
        path = request.path

        if path in LOGIN_PATHS:
            username = (request.POST.get("username") or "").strip().lower() or "-"
            user_key = "ratelimit:login:user:%s:%s" % (username, ip)
            ip_key = "ratelimit:login:ip:%s" % ip

            if _count(user_key) >= LOGIN_USER_LIMIT[0]:
                return _too_many(LOGIN_USER_LIMIT[1], request)
            if _count(ip_key) >= LOGIN_IP_LIMIT[0]:
                return _too_many(LOGIN_IP_LIMIT[1], request)

            response = self.get_response(request)
            if response.status_code in (301, 302):
                cache.delete(user_key)      # good login: clear the username+IP counter only
            else:
                _hit(user_key, LOGIN_USER_LIMIT[1])
                _hit(ip_key, LOGIN_IP_LIMIT[1])
            return response

        if path == SIGNUP_PATH:
            if _count("ratelimit:signup:ip:%s" % ip) >= SIGNUP_IP_LIMIT[0]:
                return _too_many(SIGNUP_IP_LIMIT[1], request)
            _hit("ratelimit:signup:ip:%s" % ip, SIGNUP_IP_LIMIT[1])
            return self.get_response(request)

        if path == PASSWORD_RESET_PATH:
            if _count("ratelimit:reset:ip:%s" % ip) >= PASSWORD_RESET_IP_LIMIT[0]:
                return _too_many(PASSWORD_RESET_IP_LIMIT[1], request)
            _hit("ratelimit:reset:ip:%s" % ip, PASSWORD_RESET_IP_LIMIT[1])
            return self.get_response(request)

        return self.get_response(request)
