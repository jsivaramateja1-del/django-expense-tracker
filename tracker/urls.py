from django.conf import settings
from django.contrib import admin
from django.templatetags.static import static as static_url
from django.urls import include, path
from django.views.generic import RedirectView
from rest_framework.routers import DefaultRouter

from expenses.views import BudgetViewSet, CategoryViewSet, ExpenseViewSet, IncomeViewSet
from users.views import RememberLoginView, SignupView

router = DefaultRouter()
router.register("expenses", ExpenseViewSet, basename="expense")
router.register("incomes", IncomeViewSet, basename="income")
router.register("categories", CategoryViewSet, basename="category")
router.register("budgets", BudgetViewSet, basename="budget")

urlpatterns = [
    path("", RedirectView.as_view(url="/expenses/")),
    path("favicon.ico", RedirectView.as_view(url=static_url("favicon.svg"))),
    path("admin/", admin.site.urls),
    path("accounts/login/", RememberLoginView.as_view(), name="login"),
    path("accounts/signup/", SignupView.as_view(), name="signup"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("api/", include(router.urls)),
    path("api-auth/", include("rest_framework.urls")),
    path("expenses/", include("expenses.urls")),
]

if settings.DEBUG:
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns += debug_toolbar_urls()
