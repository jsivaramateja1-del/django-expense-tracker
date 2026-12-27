from django.urls import path

from . import views

urlpatterns = [
    path("", views.expense_list),
    path("budgets/", views.budgets),
    path("report/", views.report),
    path("income/", views.income_list),
    path("income/<int:pk>/", views.income_detail),
    path("<int:pk>/", views.expense_detail),
    path("category/<str:name>/", views.expense_category),
    path("class/", views.ExpenseListView.as_view()),
    path("class/<int:pk>/", views.ExpenseDetailView.as_view()),
]
