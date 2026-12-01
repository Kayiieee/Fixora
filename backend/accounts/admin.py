from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class FixoraUserAdmin(UserAdmin):
    fieldsets = (*UserAdmin.fieldsets, ("Fixora profile", {"fields": ("display_name", "role")}))
    add_fieldsets = (
        *UserAdmin.add_fieldsets,
        ("Fixora profile", {"fields": ("display_name", "role")}),
    )
    list_display = ("username", "display_name", "role", "is_active", "is_staff")
    list_filter = ("role", "is_active", "is_staff")
    search_fields = ("username", "display_name", "email")

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_view_permission(request, obj)

    def has_add_permission(self, request):
        return request.user.is_superuser and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return False
