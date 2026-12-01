from django.contrib.auth import authenticate
from rest_framework import generics, serializers, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import User
from .tokens import (
    MobileTokenAuthentication,
    create_mobile_session,
    refresh_mobile_session,
    revoke_mobile_session,
)


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=256, trim_whitespace=False, write_only=True)


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.RegexField(r"\A[A-Za-z0-9_-]{43}\Z", trim_whitespace=False)


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "display_name", "role")
        read_only_fields = ("id", "username", "role")

    def update(self, instance, validated_data):
        if "display_name" in validated_data:
            instance.display_name = validated_data["display_name"]
            instance.save(update_fields=["display_name"])
        return instance


class CredentialView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)
    throttle_classes = (ScopedRateThrottle,)

    def get_authenticate_header(self, request):
        return "Bearer"


class MobileLoginView(CredentialView):
    throttle_scope = "mobile_login"

    def post(self, request):
        credentials = LoginSerializer(data=request.data)
        credentials.is_valid(raise_exception=True)
        user = authenticate(request, **credentials.validated_data)
        if user is None:
            raise AuthenticationFailed("Invalid username or password.")
        tokens = create_mobile_session(user)
        return Response({**tokens, "profile": ProfileSerializer(user).data}, headers={"Cache-Control": "no-store"})


class MobileRefreshView(CredentialView):
    throttle_scope = "mobile_refresh"

    def post(self, request):
        token = RefreshSerializer(data=request.data)
        token.is_valid(raise_exception=True)
        return Response(
            refresh_mobile_session(token.validated_data["refresh"]), headers={"Cache-Control": "no-store"}
        )


class MobileLogoutView(CredentialView):
    throttle_scope = "mobile_logout"

    def post(self, request):
        token = RefreshSerializer(data=request.data)
        token.is_valid(raise_exception=True)
        revoke_mobile_session(token.validated_data["refresh"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class MobileProfileView(generics.RetrieveUpdateAPIView):
    authentication_classes = (MobileTokenAuthentication,)
    serializer_class = ProfileSerializer
    http_method_names = ("get", "patch", "head", "options")

    def get_object(self):
        return self.request.user
