from django.db import IntegrityError, transaction
from rest_framework import filters, serializers, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination


class ReferencePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class ActiveFilter(serializers.Serializer):
    active = serializers.ChoiceField(choices=("true", "false"), required=False)


class DirectoryViewSet(viewsets.ModelViewSet):
    pagination_class = ReferencePagination
    filter_backends = (filters.SearchFilter,)
    http_method_names = ("get", "post", "patch", "delete", "head", "options")
    active_field = "active"

    def filter_queryset(self, queryset):
        if self.action != "list":
            return queryset
        params = ActiveFilter(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        active = params.validated_data.get("active")
        if active is not None:
            queryset = queryset.filter(**{self.active_field: active == "true"})
        return super().filter_queryset(queryset)

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action in ("partial_update", "destroy"):
            return queryset.select_for_update()
        return queryset

    def create(self, request, *args, **kwargs):
        return self._save_response(super().create, request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        return self._save_response(super().update, request, *args, **kwargs)

    def _save_response(self, action, request, *args, **kwargs):
        try:
            with transaction.atomic():
                return action(request, *args, **kwargs)
        except IntegrityError as error:
            if getattr(error.__cause__, "sqlstate", None) == "23505":
                raise ValidationError({"detail": "A record with this identifier already exists."}) from error
            raise

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_destroy(self, instance):
        setattr(instance, self.active_field, False)
        instance.save(update_fields=[self.active_field])
