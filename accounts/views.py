from django.contrib.auth import authenticate
from django.db.models import Q
from rest_framework import permissions, status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from patients.models import Patient
from .models import User
from .serializers import LoginSerializer, MeSerializer, SignupSerializer


def _display_name(user: User) -> str:
    full = f"{(user.first_name or '').strip()} {(user.last_name or '').strip()}".strip()
    return full or user.username or "User"


def _issue_tokens_dict(user: User) -> dict:
    refresh = RefreshToken.for_user(user)
    return {
        "id": str(user.id),
        "name": _display_name(user),
        "role": user.role,
        "token": str(refresh.access_token),
        "refresh": str(refresh),
    }


class SignupView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = SignupSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"].lower()
        password = serializer.validated_data["password"]

        if User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
            raise ValidationError({"detail": "User with this email already exists"})

        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            role=User.Role.PATIENT,
        )

        display_name = email.split('@')[0]
        Patient.objects.create(
            owner=user,
            name=display_name,
            age=25,
            gender="unspecified",
            contact_email=email,
            contact_phone=user.phone or "",
        )

        return Response(_issue_tokens_dict(user), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = LoginSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)

        email_or_username = (
            serializer.validated_data.get("email") or
            serializer.validated_data.get("username") or ""
        ).strip()
        password = serializer.validated_data["password"]

        user = authenticate(request, username=email_or_username, password=password)

        if user is None and "@" in email_or_username:
            try:
                u = User.objects.get(email__iexact=email_or_username)
                user = authenticate(request, username=u.username, password=password)
            except User.DoesNotExist:
                pass

        if user is None:
            raise AuthenticationFailed("Invalid credentials")

        return Response(_issue_tokens_dict(user), status=status.HTTP_200_OK)


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception:
                pass
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = MeSerializer

    def get(self, request):
        u = request.user
        data = {
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "first_name": u.first_name,
            "last_name": u.last_name,
            "role": getattr(u, "role", None),
            "phone": getattr(u, "phone", None),
            "name": _display_name(u),
        }
        return Response(self.serializer_class(data).data)