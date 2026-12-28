from django.urls import path

from . import views

urlpatterns = [
    path("", views.expense_list),
    path("budgets/", views.budgets),
    path("budgets/add/", views.budget_create),
    path("budgets/<int:pk>/edit/", views.budget_edit),
    path("budgets/<int:pk>/delete/", views.budget_delete),
    path("report/", views.report),
    path("report/export/", views.report_export),
    path("api/hello/", views.api_hello),
    path("api/summary/", views.api_summary),
    path("api/report/", views.api_report),
    path("api/expenses/", views.api_expenses),
    path("api/incomes/", views.api_incomes),
    path("add/", views.expense_create),
    path("undo-delete/", views.expense_undo_delete),
    path("split/", views.split_bill),
    path("friends/", views.friends_list),
    path("friends/add/", views.friend_create),
    path("friends/<int:pk>/edit/", views.friend_edit),
    path("friends/<int:pk>/delete/", views.friend_delete),
    path("income/", views.income_list),
    path("income/add/", views.income_create),
    path("income/<int:pk>/", views.income_detail),
    path("income/<int:pk>/edit/", views.income_edit),
    path("income/<int:pk>/delete/", views.income_delete),
    path("<int:pk>/", views.expense_detail),
    path("<int:pk>/edit/", views.expense_edit),
    path("<int:pk>/delete/", views.expense_delete),
    path("category/<str:name>/", views.expense_category),
]
