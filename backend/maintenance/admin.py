from django.contrib import admin

from .models import Assignment, Attachment, AuditEvent, MaintenanceUpdate, ServiceRequest, StatusHistory


class InspectionAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ServiceRequest)
class ServiceRequestAdmin(InspectionAdmin):
    list_display = ("reference", "room", "status", "priority", "submitted_at")
    list_filter = ("status", "priority")
    list_select_related = ("room__building",)
    search_fields = ("reference", "description", "requester__username")


@admin.register(Attachment)
class AttachmentAdmin(InspectionAdmin):
    list_display = ("request", "purpose", "media_type", "byte_size", "created_at")
    exclude = ("storage_key",)


admin.site.register((Assignment, AuditEvent, MaintenanceUpdate, StatusHistory), InspectionAdmin)
