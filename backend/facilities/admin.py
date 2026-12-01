from django.contrib import admin

from .models import Building, Category, Room


@admin.register(Building, Category)
class ReferenceAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "active")
    list_filter = ("active",)
    search_fields = ("code", "name")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Room)
class RoomAdmin(ReferenceAdmin):
    list_display = ("code", "name", "building", "active")
    list_filter = ("building", "active")
    search_fields = ("code", "name", "building__code")
