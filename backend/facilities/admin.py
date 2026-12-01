from django import forms
from django.contrib import admin

from .models import Building, Category, Room


@admin.register(Building, Category)
class ReferenceAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "active")
    list_filter = ("active",)
    search_fields = ("code", "name")

    def has_delete_permission(self, request, obj=None):
        return False


class RoomAdminForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ("building", "code", "name", "active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["building"].disabled = self.instance.pk is not None


@admin.register(Room)
class RoomAdmin(ReferenceAdmin):
    form = RoomAdminForm
    list_display = ("code", "name", "building", "active")
    list_filter = ("building", "active")
    search_fields = ("code", "name", "building__code")
