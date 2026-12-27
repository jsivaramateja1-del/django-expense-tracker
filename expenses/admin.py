from django.contrib import admin
from .models import Expense, Tag, Budget, Category, Income, Friend

admin.site.register(Expense)
admin.site.register(Tag)
admin.site.register(Budget)
admin.site.register(Category)
admin.site.register(Income)
admin.site.register(Friend)
