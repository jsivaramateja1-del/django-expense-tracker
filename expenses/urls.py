from django.urls import path

from . import views

urlpatterns = [
    path("", views.expense_list),
    path("budgets/", views.budgets),
    path("budgets/add/", views.budget_create),
    path("report/", views.report),
    path("report/export/", views.report_export),
    path("api/hello/", views.api_hello),
    path("api/summary/", views.api_summary),
    path("api/report/", views.api_report),
    path("add/", views.expense_create),
    path("split/", views.split_bill),
    path("income/", views.income_list),
    path("income/add/", views.income_create),
    path("income/<int:pk>/", views.income_detail),
    path("income/<int:pk>/edit/", views.income_edit),
    path("income/<int:pk>/delete/", views.income_delete),
    path("<int:pk>/", views.expense_detail),
    path("<int:pk>/edit/", views.expense_edit),
    path("<int:pk>/delete/", views.expense_delete),
    path("category/<str:name>/", views.expense_category),
    path("class/", views.ExpenseListView.as_view()),
    path("class/<int:pk>/", views.ExpenseDetailView.as_view()),
]
