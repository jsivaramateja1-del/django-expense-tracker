from django.urls import path

from . import views

urlpatterns = [
    path("", views.expense_list),
    path("budgets/", views.budgets),
    path("report/", views.report),
    path("report/export/", views.report_export),
    path("income/", views.income_list),
    path("income/<int:pk>/", views.income_detail),
    path("income/<int:pk>/delete/", views.income_delete),
    path("<int:pk>/", views.expense_detail),
    path("<int:pk>/delete/", views.expense_delete),
    path("category/<str:name>/", views.expense_category),
    path("class/", views.ExpenseListView.as_view()),
    path("class/<int:pk>/", views.ExpenseDetailView.as_view()),
]
