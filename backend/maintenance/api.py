from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import filters, mixins, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.reverse import reverse

from accounts.models import Role
from accounts.permissions import has_role
from config.api import ReferencePagination

from .access import visible_requests
from .evidence import evidence_storage, prepare_photo
from .models import Attachment, ServiceRequest, StatusHistory
from .submission import edit_request, submit_request


class RequestAccess(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return has_role(request.user, Role.REQUESTER, Role.TECHNICIAN, Role.ADMINISTRATOR)
        return has_role(request.user, Role.REQUESTER)


class RequestSerializer(serializers.ModelSerializer):
    building = serializers.IntegerField(source="room.building_id", read_only=True)

    class Meta:
        model = ServiceRequest
        fields = (
            "id", "reference", "building", "room", "category", "description",
            "status", "priority", "submitted_at", "updated_at",
        )
        read_only_fields = ("id", "reference", "status", "priority", "submitted_at", "updated_at")
        extra_kwargs = {"description": {"max_length": 2000}}

    def update(self, instance, validated_data):
        return edit_request(
            request_id=instance.pk, requester=self.context["request"].user, **validated_data
        )


class RequestSubmissionSerializer(RequestSerializer):
    photo = serializers.FileField(write_only=True)

    class Meta(RequestSerializer.Meta):
        fields = (*RequestSerializer.Meta.fields, "photo")

    def validate_photo(self, upload):
        return prepare_photo(upload)

    def create(self, validated_data):
        return submit_request(requester=self.context["request"].user, **validated_data)


class AttachmentSerializer(serializers.ModelSerializer):
    content_url = serializers.SerializerMethodField()

    class Meta:
        model = Attachment
        fields = ("id", "purpose", "media_type", "byte_size", "created_at", "content_url")

    def get_content_url(self, attachment):
        return reverse(
            "request-attachment-content",
            kwargs={"pk": attachment.request_id, "file_id": attachment.pk},
            request=self.context["request"],
        )


class HistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = StatusHistory
        fields = ("id", "from_status", "to_status", "created_at")


class RequestViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin, viewsets.GenericViewSet,
):
    serializer_class = RequestSerializer
    permission_classes = (RequestAccess,)
    parser_classes = (JSONParser, MultiPartParser, FormParser)
    pagination_class = ReferencePagination
    http_method_names = ("get", "post", "patch", "head", "options")
    filter_backends = (filters.SearchFilter,)
    search_fields = ("description", "reference")

    def get_queryset(self):
        queryset = ServiceRequest.objects.select_related("room").order_by("-submitted_at", "-pk")
        return visible_requests(self.request.user, queryset)

    def filter_queryset(self, queryset):
        if self.action == "list":
            return super().filter_queryset(queryset)
        return queryset

    def get_serializer_class(self):
        if self.action == "create":
            return RequestSubmissionSerializer
        return super().get_serializer_class()

    @action(detail=True, methods=["get"])
    def attachments(self, request, pk=None):
        attachments = self.get_object().attachments.order_by("created_at", "pk")
        return Response(AttachmentSerializer(attachments, many=True, context=self.get_serializer_context()).data)

    @action(
        detail=True, methods=["get"], url_path=r"attachments/(?P<file_id>[0-9]+)/content",
        url_name="attachment-content",
    )
    def attachment_content(self, request, pk=None, file_id=None):
        attachment = get_object_or_404(self.get_object().attachments, pk=file_id)
        try:
            photo = evidence_storage().open(attachment.storage_key)
        except FileNotFoundError:
            raise Http404 from None
        response = FileResponse(photo, content_type=attachment.media_type, filename="evidence.jpg")
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        events = self.get_object().status_history.order_by("created_at", "pk")
        return Response(HistorySerializer(events, many=True).data)
