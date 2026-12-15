from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.tokens import MobileTokenAuthentication
from config.api import ReferencePagination
from maintenance.models import Status

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    reference = serializers.UUIDField(source="request.reference", read_only=True)
    request_title = serializers.CharField(source="request.title", read_only=True)
    room_name = serializers.CharField(source="request.room.name", read_only=True)
    event_status = serializers.SerializerMethodField()

    def get_event_status(self, notification) -> str | None:
        if notification.kind == "assignment":
            return Status.ASSIGNED
        if notification.kind == "status":
            status = notification.event_key.rsplit(":", 1)[-1]
            if status in Status.values:
                return status
        return None

    class Meta:
        model = Notification
        fields = ("id", "kind", "reference", "request_id", "request_title", "room_name", "event_status", "created_at", "read_at")
        read_only_fields = fields


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    authentication_classes = (MobileTokenAuthentication,)
    serializer_class = NotificationSerializer
    pagination_class = ReferencePagination

    def get_queryset(self):
        queryset = Notification.objects.filter(recipient=self.request.user).select_related("request__room").order_by("-created_at", "-pk")
        unread = self.request.query_params.get("unread")
        if unread == "true": queryset = queryset.filter(read_at__isnull=True)
        if unread == "false": queryset = queryset.filter(read_at__isnull=False)
        return queryset

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        notification = self.get_object()
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response(NotificationSerializer(notification).data)
