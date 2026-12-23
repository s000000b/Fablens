from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class FabLensUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("FabLens", {"fields": ("nickname", "bio")}),)
    list_display = ("username", "nickname", "email", "is_staff")
