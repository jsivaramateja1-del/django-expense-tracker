"""Day 23 Level 3 — the other two DRF pagination styles, tried on the income API.

  /api/incomes/                  -> PageNumberPagination (the global default, ?page=2)
  /api/incomes/?paginate=offset  -> LimitOffsetPagination (?limit=5&offset=10)
  /api/incomes/?paginate=cursor  -> CursorPagination    (?cursor=...)

Cursor pagination is the one an infinite-scroll feed (Instagram-like) wants: the
cursor is an opaque pointer into a fixed ordering, so new rows arriving at the
top do not shift the pages the way OFFSET does.
"""

from rest_framework.pagination import CursorPagination, LimitOffsetPagination


class IncomeLimitOffsetPagination(LimitOffsetPagination):
    default_limit = 5
    max_limit = 100


class IncomeCursorPagination(CursorPagination):
    page_size = 5
    ordering = ("-date", "-id")      # unique tie-breaker so the cursor is stable
