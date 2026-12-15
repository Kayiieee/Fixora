from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import filters, mixins, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.reverse import reverse

from accounts.models import Role
from accounts.permissions import has_role
from config.api import ReferencePagination

from .access import visible_requests
from .evidence import evidence_storage, open_evidence_preview, prepare_photo
from .models import Attachment, Priority, ServiceRequest, StatusHistory
from .submission import edit_request, submit_request
from .workflow import (
    acknowledge_request, add_update, assign_request, close_request,
    complete_request, review_request, set_priority, start_request,
)


class RequestAccess(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return has_role(request.user, Role.REQUESTER, Role.TECHNICIAN, Role.ADMINISTRATOR)
        if view.action in ("create", "update", "partial_update"):
            return has_role(request.user, Role.REQUESTER)
        return has_role(request.user, Role.REQUESTER, Role.TECHNICIAN, Role.ADMINISTRATOR)


class PriorityActionSerializer(serializers.Serializer):
    priority = serializers.ChoiceField(choices=Priority.choices)


class AssignmentActionSerializer(serializers.Serializer):
    technician = serializers.IntegerField(min_value=1)


class UpdateActionSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=4000, allow_blank=False)
    operation_key = serializers.UUIDField(required=False)


class RequestSerializer(serializers.ModelSerializer):
    title = serializers.CharField(read_only=True)
    building = serializers.IntegerField(source="room.building_id", read_only=True)
    room_name = serializers.CharField(source="room.name", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = ServiceRequest
        fields = (
            "id", "reference", "title", "building", "room", "room_name", "category", "category_name", "description",
            "status", "priority", "submitted_at", "updated_at", "acknowledged_at",
        )
        read_only_fields = ("id", "reference", "status", "priority", "submitted_at", "updated_at", "acknowledged_at")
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
        request = self.context["request"]
        submission_key = None
        if "Idempotency-Key" in request.headers:
            serializer = SubmissionKeySerializer(data={"key": request.headers["Idempotency-Key"]})
            serializer.is_valid(raise_exception=True)
            submission_key = serializer.validated_data["key"]
        return submit_request(requester=request.user, submission_key=submission_key, **validated_data)


class SubmissionKeySerializer(serializers.Serializer):
    key = serializers.UUIDField()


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
        queryset = ServiceRequest.objects.select_related("room", "category").order_by("-submitted_at", "-pk")
        return visible_requests(self.request.user, queryset)

    def filter_queryset(self, queryset):
        if self.action == "list":
            return super().filter_queryset(queryset)
        return queryset

    def get_serializer_class(self):
        if self.action == "create":
            return RequestSubmissionSerializer
        return super().get_serializer_class()

    def _action_response(self, item):
        return Response(RequestSerializer(item, context=self.get_serializer_context()).data)

    @action(detail=False, methods=["get"], url_path="submission")
    def submission(self, request):
        if not has_role(request.user, Role.REQUESTER):
            raise PermissionDenied("Requester access required.")
        filters = SubmissionKeySerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        reference = ServiceRequest.objects.filter(
            requester=request.user, submission_key=filters.validated_data["key"],
        ).values_list("reference", flat=True).first()
        return Response(
            {"reference": str(reference) if reference is not None else None},
            headers={"Cache-Control": "private, no-store"},
        )

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        if not has_role(request.user, Role.ADMINISTRATOR):
            return Response({"detail": "Administrator access required."}, status=403)
        return self._action_response(review_request(request_id=self.get_object().pk, actor=request.user))

    @action(detail=True, methods=["patch"])
    def priority(self, request, pk=None):
        if not has_role(request.user, Role.ADMINISTRATOR):
            return Response({"detail": "Administrator access required."}, status=403)
        serializer = PriorityActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self._action_response(set_priority(request_id=self.get_object().pk, actor=request.user, priority=serializer.validated_data["priority"]))

    @action(detail=True, methods=["post"])
    def assignments(self, request, pk=None):
        if not has_role(request.user, Role.ADMINISTRATOR):
            return Response({"detail": "Administrator access required."}, status=403)
        serializer = AssignmentActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = assign_request(request_id=self.get_object().pk, actor=request.user, technician_id=serializer.validated_data["technician"])
        return self._action_response(assignment.request)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        if not has_role(request.user, Role.TECHNICIAN):
            return Response({"detail": "Technician access required."}, status=403)
        return self._action_response(start_request(request_id=self.get_object().pk, actor=request.user))

    @action(detail=True, methods=["post"])
    def updates(self, request, pk=None):
        if not has_role(request.user, Role.TECHNICIAN):
            return Response({"detail": "Technician access required."}, status=403)
        serializer = UpdateActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        update = add_update(request_id=self.get_object().pk, actor=request.user, **serializer.validated_data)
        return Response({"id": update.pk, "kind": update.kind, "note": update.note}, status=201)

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def complete(self, request, pk=None):
        if not has_role(request.user, Role.TECHNICIAN):
            return Response({"detail": "Technician access required."}, status=403)
        note = str(request.data.get("note", "")).strip()
        photo = request.FILES.get("photo")
        if not note:
            raise serializers.ValidationError({"note": "This field is required."})
        if photo is None:
            raise serializers.ValidationError({"photo": "Completion evidence is required."})
        return self._action_response(complete_request(request_id=self.get_object().pk, actor=request.user, note=note, photo=prepare_photo(photo)))

    @action(detail=True, methods=["post"])
    def acknowledge(self, request, pk=None):
        if not has_role(request.user, Role.REQUESTER):
            return Response({"detail": "Requester access required."}, status=403)
        return self._action_response(acknowledge_request(request_id=self.get_object().pk, actor=request.user))

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        if not has_role(request.user, Role.ADMINISTRATOR):
            return Response({"detail": "Administrator access required."}, status=403)
        return self._action_response(close_request(request_id=self.get_object().pk, actor=request.user))

    @action(detail=True, methods=["get"])
    def attachments(self, request, pk=None):
        attachments = self.get_object().attachments.order_by("created_at", "pk")
        return Response(AttachmentSerializer(attachments, many=True, context=self.get_serializer_context()).data)

    @action(
        detail=True, methods=["get"], url_path=r"attachments/(?P<file_id>[0-9]+)/content",
        url_name="attachment-content",
    )
    def attachment_content(self, request, pk=None, file_id=None):
        return self._attachment_response(file_id)

    @action(
        detail=True, methods=["get"], url_path=r"attachments/(?P<file_id>[0-9]+)/preview",
        url_name="attachment-preview",
    )
    def attachment_preview(self, request, pk=None, file_id=None):
        return self._attachment_response(file_id, preview=True)

    def _attachment_response(self, file_id, *, preview=False):
        attachment = get_object_or_404(self.get_object().attachments, pk=file_id)
        storage = evidence_storage()
        try:
            photo = (
                open_evidence_preview(storage, attachment.storage_key)
                if preview else storage.open(attachment.storage_key)
            )
        except FileNotFoundError:
            raise Http404 from None
        response = FileResponse(
            photo,
            content_type="image/jpeg" if preview else attachment.media_type,
            filename="evidence-preview.jpg" if preview else "evidence.jpg",
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        events = self.get_object().status_history.order_by("created_at", "pk")
        return Response(HistorySerializer(events, many=True).data)
