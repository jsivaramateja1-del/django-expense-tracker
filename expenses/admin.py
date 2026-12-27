from django.contrib import admin
from .models import Expense, Tag, Budget, Category, Income, Friend

admin.site.register(Expense)
admin.site.register(Tag)
admin.site.register(Budget)
admin.site.register(Income)
admin.site.register(Friend)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "color", "is_active")
    list_filter = ("is_active",)
