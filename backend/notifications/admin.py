from django.contrib import admin

from maintenance.admin import InspectionAdmin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(InspectionAdmin):
    list_display = ("recipient", "request", "kind", "created_at", "read_at")
