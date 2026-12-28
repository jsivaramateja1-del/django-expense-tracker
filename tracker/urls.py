from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from users.views import RememberLoginView, SignupView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", RememberLoginView.as_view(), name="login"),
    path("accounts/signup/", SignupView.as_view(), name="signup"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("expenses/", include("expenses.urls")),
]

if settings.DEBUG:
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns += debug_toolbar_urls()
