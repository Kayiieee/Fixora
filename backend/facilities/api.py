from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated

from accounts.models import Role
from accounts.permissions import IsMaintenanceAdministrator, has_role
from config.api import DirectoryViewSet
from maintenance.access import visible_requests

from .models import Building, Category, Room


class BuildingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Building
        fields = ("id", "code", "name", "active")


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "code", "name", "active")


class RoomSerializer(serializers.ModelSerializer):
    class Meta:
        model = Room
        fields = ("id", "building", "code", "name", "active")
        read_only_fields = ("building",)
        validators = []

    def validate(self, attrs):
        room = self.instance
        building = room.building if room else self.context["building"]
        code = attrs.get("code", room.code if room else None)
        matching = Room.objects.filter(building=building, code=code)
        if room is not None:
            matching = matching.exclude(pk=room.pk)
        if matching.exists():
            raise serializers.ValidationError({"code": "This room code already exists in this building."})
        return attrs


class ReferenceViewSet(DirectoryViewSet):
    search_fields = ("code", "name")
    assignment_reference = None

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [IsAuthenticated()]
        return [IsMaintenanceAdministrator()]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if has_role(user, Role.ADMINISTRATOR):
            return queryset
        queryset = queryset.filter(active=True)
        if has_role(user, Role.TECHNICIAN):
            references = visible_requests(user).values(self.assignment_reference)
            queryset = queryset.filter(pk__in=references)
        return queryset


class BuildingViewSet(ReferenceViewSet):
    queryset = Building.objects.order_by("code", "pk")
    serializer_class = BuildingSerializer
    assignment_reference = "room__building_id"


class CategoryViewSet(ReferenceViewSet):
    queryset = Category.objects.order_by("code", "pk")
    serializer_class = CategorySerializer
    assignment_reference = "category_id"


class RoomViewSet(ReferenceViewSet):
    queryset = Room.objects.order_by("code", "pk")
    serializer_class = RoomSerializer
    assignment_reference = "room_id"

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if not has_role(user, Role.ADMINISTRATOR):
            queryset = queryset.filter(building__active=True)
        building_id = self.kwargs.get("building_pk")
        if building_id is not None:
            building = get_object_or_404(self._visible_buildings(), pk=building_id)
            queryset = queryset.filter(building=building)
        return queryset

    def _visible_buildings(self):
        user = self.request.user
        if has_role(user, Role.ADMINISTRATOR):
            return Building.objects.all()
        buildings = Building.objects.filter(active=True)
        if has_role(user, Role.TECHNICIAN):
            buildings = buildings.filter(pk__in=visible_requests(user).values("room__building_id"))
        return buildings

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.action == "create":
            context["building"] = get_object_or_404(self._visible_buildings(), pk=self.kwargs["building_pk"])
        return context

    def perform_create(self, serializer):
        serializer.save(building=serializer.context["building"])
