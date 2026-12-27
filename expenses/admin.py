from django.contrib import admin
from .models import Budget, Category, Expense, Friend, Income, Share, Tag

admin.site.register(Expense)
admin.site.register(Tag)
admin.site.register(Budget)
admin.site.register(Income)
admin.site.register(Friend)
admin.site.register(Share)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "color", "is_active")
    list_filter = ("is_active",)

admin.site.site_header = "Paisal Eda? admin"
admin.site.site_title = "Paisal Eda?"
admin.site.index_title = "Karchulu, income, budgets"
admin.site.site_url = "/expenses/"
