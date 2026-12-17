from rest_framework import permissions, viewsets
from .models import Patient
from .serializers import PatientSerializer


class PatientViewSet(viewsets.ModelViewSet):
    serializer_class = PatientSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        if user.is_staff or getattr(user, 'role', None) in ("admin", "clinician"):
            return Patient.objects.all()

        qs = Patient.objects.filter(owner=user)

        if not qs.exists() and getattr(user, 'role', None) == 'patient':
            display_name = user.get_full_name() or user.username.split('@')[0] or "المريض"
            Patient.objects.create(
                owner=user,
                name=display_name,
                age=25,
                gender="unspecified",
                contact_email=user.email,
                contact_phone=getattr(user, 'phone', '') or ''
            )
            qs = Patient.objects.filter(owner=user)

        return qs

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)