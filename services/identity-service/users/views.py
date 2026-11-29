from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from clife.auth import IsInternalService, IsServiceAdmin
from clife.events import EVENT_NAMES, publish_event

from .serializers import (
    AdminUserSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    ProfileSerializer,
    PublicUserSerializer,
    RegistrationSerializer,
)

User = get_user_model()


class RegisterView(generics.CreateAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = (permissions.AllowAny,)

    def perform_create(self, serializer):
        with transaction.atomic():
            user = serializer.save()
            publish_event(
                EVENT_NAMES["user_registered"],
                {"user_id": str(user.id), "username": user.username, "role": user.role},
                correlation_id=getattr(self.request, "correlation_id", None),
            )


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    permission_classes = (permissions.AllowAny,)


class RefreshView(TokenRefreshView):
    permission_classes = (permissions.AllowAny,)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate_refresh(self, value):
        try:
            self.token = RefreshToken(value)
        except Exception as exc:
            raise serializers.ValidationError("Invalid refresh token.") from exc
        return value

    def save(self, **kwargs):
        self.token.blacklist()


class LogoutView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_205_RESET_CONTENT)


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self):
        return self.request.user

    def perform_update(self, serializer):
        user = serializer.save()
        transaction.on_commit(
            lambda: publish_event(
                EVENT_NAMES["user_updated"],
                {"user_id": str(user.id), "username": user.username, "role": user.role},
                correlation_id=getattr(self.request, "correlation_id", None),
            )
        )


class ChangePasswordView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Password changed. Sign in again with the new password."})


class AdminUserListView(generics.ListAPIView):
    queryset = User.objects.order_by("-date_joined")
    serializer_class = AdminUserSerializer
    permission_classes = (IsServiceAdmin,)


class AdminUserDetailView(generics.RetrieveUpdateAPIView):
    queryset = User.objects.all()
    serializer_class = AdminUserSerializer
    permission_classes = (IsServiceAdmin,)
    lookup_field = "id"

    def perform_update(self, serializer):
        if serializer.instance == self.request.user and "role" in serializer.validated_data:
            raise serializers.ValidationError({"role": "You cannot change your own role."})
        user = serializer.save()
        transaction.on_commit(
            lambda: publish_event(
                EVENT_NAMES["user_updated"],
                {"user_id": str(user.id), "username": user.username, "role": user.role},
                correlation_id=getattr(self.request, "correlation_id", None),
            )
        )


class InternalUserDetailView(generics.RetrieveAPIView):
    queryset = User.objects.all()
    serializer_class = PublicUserSerializer
    permission_classes = (IsInternalService,)
    lookup_field = "id"
