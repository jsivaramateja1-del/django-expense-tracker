"""Day 26 Level 3 — activate the logged-in user's own timezone for the request."""

from django.utils import timezone


class UserTimezoneMiddleware:
    """A user with timezone "America/New_York" sees times in New York.

    timezone.activate() only changes what Django shows/converts (the database
    still stores UTC — USE_TZ = True).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        tz = getattr(user, "timezone", None) if getattr(user, "is_authenticated", False) else None
        activated = False
        if tz:
            try:
                timezone.activate(tz)
                activated = True
            except Exception:
                activated = False          # a bad zone name must never break the page
        try:
            return self.get_response(request)
        finally:
            if activated:
                timezone.deactivate()
