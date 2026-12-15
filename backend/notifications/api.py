from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.tokens import MobileTokenAuthentication
from config.api import ReferencePagination

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    reference = serializers.UUIDField(source="request.reference", read_only=True)
    request_title = serializers.CharField(source="request.title", read_only=True)

    class Meta:
        model = Notification
        fields = ("id", "kind", "reference", "request_title", "created_at", "read_at")
        read_only_fields = fields


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    authentication_classes = (MobileTokenAuthentication,)
    serializer_class = NotificationSerializer
    pagination_class = ReferencePagination

    def get_queryset(self):
        queryset = Notification.objects.filter(recipient=self.request.user).select_related("request").order_by("-created_at", "-pk")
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
