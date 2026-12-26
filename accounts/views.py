from django.contrib.auth import get_user_model

from drf_spectacular.utils import extend_schema_view
from rest_framework import generics, status
from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

from common.views import ImageUploadView
from config.schema import operation

from .schema import (
    LoginSerializer, LogoutResultSerializer, RefreshTokenSerializer, TokenPairSerializer,
)
from .permissions import IsChef
from .serializers import ChefAvatarSerializer, RegisterSerializer


User = get_user_model()


@extend_schema_view(
    patch=operation(
        "Chef profile", "Replace your avatar", "CHEF",
        {200: ChefAvatarSerializer}, request=ChefAvatarSerializer, errors=(400, 415),
        description="Upload an image up to 5 MiB as the multipart avatar field.",
    ),
)
class ChefAvatarUploadView(ImageUploadView):
    serializer_class = ChefAvatarSerializer
    permission_classes = [IsChef]

    def get_object(self):
        return self.request.user


@extend_schema_view(
    post=operation(
        "Authentication", "Register a customer", "Public", {201: RegisterSerializer},
        request=RegisterSerializer, errors=(400, 401),
        description="Passwords must match. Supplying an invalid bearer token returns 401.",
    ),
)
class RegisterView(generics.CreateAPIView):

    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


@extend_schema_view(
    post=operation(
        "Authentication", "Sign in", "Public", {200: TokenPairSerializer},
        request=LoginSerializer, errors=(400, 401),
    ),
)
class LoginView(TokenObtainPairView):

    permission_classes = [AllowAny]


@extend_schema_view(
    post=operation(
        "Authentication", "Rotate a refresh token", "Public", {200: TokenPairSerializer},
        request=RefreshTokenSerializer, errors=(400, 401),
    ),
)
class RefreshView(TokenRefreshView):

    permission_classes = [AllowAny]


@extend_schema_view(
    post=operation(
        "Authentication", "Sign out", "Authenticated", {205: LogoutResultSerializer},
        request=RefreshTokenSerializer, errors=(400, 403),
        description="Blacklist the signed-in user's refresh token.",
    ),
)
class LogoutView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        refresh_token = request.data.get("refresh")

        if not refresh_token:
            raise ValidationError(
                "Refresh token is required."
            )

        try:
            token = RefreshToken(refresh_token)

            if str(token.get("user_id")) != str(request.user.pk):
                raise PermissionDenied(
                    "Invalid token owner."
                )

            token.blacklist()

        except TokenError:
            raise ValidationError(
                "Invalid or expired refresh token."
            )

        return Response(
            {"detail": "Successfully logged out."},
            status=status.HTTP_205_RESET_CONTENT,
        )
