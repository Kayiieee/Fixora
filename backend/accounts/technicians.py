from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from config.api import DirectoryViewSet

from .models import Role, User
from .permissions import IsMaintenanceAdministrator


class TechnicianSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, max_length=256, trim_whitespace=False)

    class Meta:
        model = User
        fields = ("id", "username", "display_name", "email", "role", "is_active", "password")
        read_only_fields = ("id", "role")

    def validate(self, attrs):
        password = attrs.get("password")
        username = attrs.get("username")
        if self.instance and username is not None and username != self.instance.username:
            raise serializers.ValidationError({"username": "The technician username cannot be changed."})
        if password is not None:
            candidate = User(
                username=attrs.get("username", self.instance.username if self.instance else ""),
                display_name=attrs.get("display_name", self.instance.display_name if self.instance else ""),
                email=attrs.get("email", self.instance.email if self.instance else ""),
            )
            try:
                validate_password(password, candidate)
            except DjangoValidationError as error:
                raise serializers.ValidationError({"password": error.messages}) from error
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(role=Role.TECHNICIAN, **validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        if password is not None:
            instance.set_password(password)
            validated_data["password"] = instance.password
        if validated_data.get("is_active") is False or password is not None:
            instance.mobile_sessions.all().delete()
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save(update_fields=validated_data)
        return instance


class TechnicianViewSet(DirectoryViewSet):
    queryset = User.objects.filter(role=Role.TECHNICIAN, is_staff=False, is_superuser=False).order_by(
        "username", "pk"
    )
    serializer_class = TechnicianSerializer
    permission_classes = (IsMaintenanceAdministrator,)
    search_fields = ("username", "display_name", "email")
    active_field = "is_active"

    def perform_destroy(self, instance):
        super().perform_destroy(instance)
        instance.mobile_sessions.all().delete()
