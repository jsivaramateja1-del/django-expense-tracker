from django.http import HttpResponse
from django.shortcuts import render
from django.views import View

def expense_list(request):
    return render(request, "expenses/expense_list.html")
def expense_detail(request, pk):
    return render(request, "expenses/expense_detail.html", {"pk": pk})
def expense_category(request, name):
    return render(request, "expenses/expense_category.html", {"name": name})

class ExpenseListView(View):
    def get(self, response):
        return HttpResponse("My Expenses Page 💸 (class view)")
class ExpenseDetailView(View):
    def get(self, request, pk):
        return HttpResponse(f"Expense number {pk} details (class view)")