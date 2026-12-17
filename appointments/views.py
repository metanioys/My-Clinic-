from datetime import datetime, timedelta
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Appointment,
    AppointmentType,
    ClinicHoliday,
    ClinicProfile,
    Location,
    Provider,
    WorkingHour,
)
from .serializers import (
    AppointmentSerializer,
    AppointmentCreateSerializer,
    AppointmentTypeSerializer,
    ClinicHolidaySerializer,
    ClinicPublicProfileSerializer,
    LocationSerializer,
    ProviderSerializer,
    WorkingHourSerializer,
)


class AppointmentPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


class IsAdminOrClinician(permissions.BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        return request.user.is_staff or getattr(request.user, "role", None) in (
            "admin",
            "clinician",
        )


class ProviderViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Provider.objects.all()
    serializer_class = ProviderSerializer
    permission_classes = [permissions.AllowAny]


class LocationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Location.objects.all()
    serializer_class = LocationSerializer
    permission_classes = [permissions.AllowAny]


class AppointmentTypeViewSet(viewsets.ModelViewSet):
    serializer_class = AppointmentTypeSerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [permissions.AllowAny()]
        return [IsAdminOrClinician()]

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated and (
            user.is_staff or getattr(user, "role", None) in ("admin", "clinician")
        ):
            return AppointmentType.objects.all()
        return AppointmentType.objects.filter(
            is_active=True, allow_patient_booking=True
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        has_appointments = Appointment.objects.filter(
            appointment_type=instance
        ).exists()
        if has_appointments:
            instance.is_active = False
            instance.allow_patient_booking = False
            instance.save()
            return Response(
                {
                    "detail": "تم تعطيل الخدمة بنجاح وإلغاء إتاحتها للحجز لاحتوائها على مواعيد سابقة."
                },
                status=status.HTTP_200_OK,
            )
        return super().destroy(request, *args, **kwargs)


class ClinicPublicProfileView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        clinic = ClinicProfile.objects.first()
        if not clinic:
            clinic = ClinicProfile.objects.create()
        return Response(
            ClinicPublicProfileSerializer(clinic).data, status=status.HTTP_200_OK
        )


class ClinicSettingsView(APIView):
    permission_classes = [IsAdminOrClinician]

    def get(self, request):
        clinic = ClinicProfile.objects.first()
        if not clinic:
            clinic = ClinicProfile.objects.create()
        return Response(ClinicPublicProfileSerializer(clinic).data)

    def patch(self, request):
        clinic = ClinicProfile.objects.first()
        if not clinic:
            clinic = ClinicProfile.objects.create()
        serializer = ClinicPublicProfileSerializer(
            clinic, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

    
        if clinic.doctor_name_ar:
            Provider.objects.all().update(name=clinic.doctor_name_ar)
        if clinic.clinic_name_ar or clinic.address_ar:
            Location.objects.all().update(
                name=clinic.clinic_name_ar or "عيادة دنتال كير التخصصية",
                address=clinic.address_ar or "",
            )

        return Response(serializer.data)


class WorkingHoursBulkView(APIView):
    permission_classes = [IsAdminOrClinician]

    def get(self, request):
        clinic = ClinicProfile.objects.first()
        hours = WorkingHour.objects.filter(clinic=clinic).order_by("day_of_week")
        return Response(WorkingHourSerializer(hours, many=True).data)

    def put(self, request):
        clinic = ClinicProfile.objects.first()
        data = request.data
        if isinstance(data, dict):
            data = data.get("working_hours") or data.get("days") or []

        if not isinstance(data, list):
            return Response(
                {"detail": "Expected a list of 7 days."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for item in data:
                if not isinstance(item, dict):
                    continue
                day = item.get("day_of_week")
                if day is None:
                    continue
                WorkingHour.objects.update_or_create(
                    clinic=clinic,
                    day_of_week=day,
                    defaults={
                        "day_code": item.get("day_code", ""),
                        "is_working_day": item.get("is_working_day", False),
                        "start_time": item.get("start_time") or None,
                        "end_time": item.get("end_time") or None,
                        "break_start": item.get("break_start") or None,
                        "break_end": item.get("break_end") or None,
                    },
                )
        hours = WorkingHour.objects.filter(clinic=clinic).order_by("day_of_week")
        return Response(
            WorkingHourSerializer(hours, many=True).data, status=status.HTTP_200_OK
        )


class ClinicBookingReadinessView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        clinic = ClinicProfile.objects.first()
        active_services_count = AppointmentType.objects.filter(
            is_active=True, allow_patient_booking=True
        ).count()
        has_working_days = (
            WorkingHour.objects.filter(clinic=clinic, is_working_day=True).exists()
            if clinic
            else False
        )

        can_book = bool(
            clinic
            and clinic.is_setup_completed
            and active_services_count > 0
            and has_working_days
        )
        reason = None
        if not can_book:
            if not clinic or not clinic.is_setup_completed:
                reason = "Clinic setup is not completed yet."
            elif active_services_count == 0:
                reason = "No active bookable services available."
            elif not has_working_days:
                reason = "No active working schedule configured."

        return Response(
            {
                "can_book": can_book,
                "reason": reason,
                "active_services_count": active_services_count,
                "cancellation_cutoff_hours": getattr(
                    clinic, "cancellation_cutoff_hours", 24
                ),
                "currency": "SAR",
                "timezone": getattr(clinic, "timezone", "Asia/Riyadh"),
            },
            status=status.HTTP_200_OK,
        )


class AvailableSlotsView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        service_id = request.query_params.get("service_id") or request.query_params.get(
            "appointment_type_id"
        )
        date_str = request.query_params.get("date")

        if not service_id or not date_str:
            return Response(
                {"detail": "Both 'service_id' and 'date' parameters are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return Response(
                {"detail": "Invalid date format. Use YYYY-MM-DD."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            service = AppointmentType.objects.get(
                id=service_id, is_active=True, allow_patient_booking=True
            )
        except AppointmentType.DoesNotExist:
            return Response(
                {"detail": "Service not found or not bookable."},
                status=status.HTTP_404_NOT_FOUND,
            )

        clinic = ClinicProfile.objects.first()
        day_of_week = (target_date.weekday() + 1) % 7
        day_codes = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
        day_code = day_codes[day_of_week]

        base_response = {
            "date": date_str,
            "day_of_week": day_of_week,
            "day_code": day_code,
            "service_id": service.id,
            "service_name": service.name_ar or service.name_en,
            "duration_minutes": service.duration_minutes,
            "slots": [],
        }

        if target_date < timezone.now().date():
            base_response["reason"] = "Date is in the past."
            return Response(base_response, status=status.HTTP_200_OK)

        holiday = ClinicHoliday.objects.filter(
            clinic=clinic, start_date__lte=target_date, end_date__gte=target_date
        ).first()
        if holiday:
            base_response["reason"] = f"Clinic is closed for holiday: {holiday.title}"
            return Response(base_response, status=status.HTTP_200_OK)

        working_hour = WorkingHour.objects.filter(
            clinic=clinic, day_of_week=day_of_week, is_working_day=True
        ).first()
        if not working_hour or not working_hour.start_time or not working_hour.end_time:
            base_response["reason"] = "Clinic is closed on this day."
            return Response(base_response, status=status.HTTP_200_OK)

        slot_duration = timedelta(minutes=service.duration_minutes)
        buffer_after = timedelta(minutes=service.buffer_after_min or 0)
        step = slot_duration + buffer_after

        start_dt = datetime.combine(target_date, working_hour.start_time)
        end_dt = datetime.combine(target_date, working_hour.end_time)

        break_start_dt = (
            datetime.combine(target_date, working_hour.break_start)
            if working_hour.break_start
            else None
        )
        break_end_dt = (
            datetime.combine(target_date, working_hour.break_end)
            if working_hour.break_end
            else None
        )

        booked_times = set(
            Appointment.objects.filter(
                appointment_date=target_date,
                status__in=["pending", "confirmed", "scheduled"],
            ).values_list("appointment_time", flat=True)
        )

        current_slot = start_dt
        available_slots = []

        while current_slot + slot_duration <= end_dt:
            slot_time = current_slot.time()
            slot_end = current_slot + slot_duration

            in_break = False
            if break_start_dt and break_end_dt:
                if not (slot_end <= break_start_dt or current_slot >= break_end_dt):
                    in_break = True

            is_booked = slot_time in booked_times

            if not in_break and not is_booked:
                available_slots.append(
                    {
                        "time": slot_time.strftime("%H:%M:%S"),
                        "formatted": current_slot.strftime("%I:%M %p"),
                    }
                )

            current_slot += step

        base_response["slots"] = available_slots
        return Response(base_response, status=status.HTTP_200_OK)


class ClinicHolidayViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminOrClinician]
    serializer_class = ClinicHolidaySerializer
    queryset = ClinicHoliday.objects.all().order_by("start_date")

    def perform_create(self, serializer):
        clinic = ClinicProfile.objects.first()
        serializer.save(clinic=clinic)


class AppointmentViewSet(viewsets.ModelViewSet):

    permission_classes = [permissions.IsAuthenticated]
    pagination_class = AppointmentPagination

    def get_serializer_class(self):
        if self.action == "create":
            return AppointmentCreateSerializer
        return AppointmentSerializer

    def create(self, request, *args, **kwargs):
        print("📥 Incoming Appointment Payload:", request.data)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = serializer.save(status="pending")

        read_serializer = AppointmentSerializer(
            appointment, context={"request": request}
        )
        headers = self.get_success_headers(read_serializer.data)
        return Response(
            read_serializer.data, status=status.HTTP_201_CREATED, headers=headers
        )

    def get_queryset(self):
        queryset = Appointment.objects.all().select_related(
            "provider", "appointment_type", "location", "patient__owner"
        )
        user = self.request.user
        if getattr(user, "role", None) == "patient":
            queryset = queryset.filter(patient__owner=user)

        patient_id = self.request.query_params.get("patient_id")
        provider_id = self.request.query_params.get("provider_id")
        location_id = self.request.query_params.get("location_id")
        status_filter = self.request.query_params.get("status")

        if patient_id:
            queryset = queryset.filter(patient_id=patient_id)
        if provider_id:
            queryset = queryset.filter(provider_id=provider_id)
        if location_id:
            queryset = queryset.filter(location_id=location_id)
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        return queryset

    def perform_create(self, serializer):
        serializer.save(status="pending")

    @action(detail=False, methods=["get"])
    def upcoming(self, request):
        active_statuses = ["confirmed", "pending", "scheduled"]
        queryset = (
            self.get_queryset()
            .filter(
                appointment_date__gte=timezone.now().date(), status__in=active_statuses
            )
            .order_by("appointment_date", "appointment_time")
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(
                AppointmentSerializer(page, many=True).data
            )
        return Response(AppointmentSerializer(queryset, many=True).data)

    @action(detail=False, methods=["get"])
    def past(self, request):
        today = timezone.now().date()
        queryset = (
            self.get_queryset()
            .filter(
                Q(status__in=["completed", "cancelled", "no_show"])
                | Q(appointment_date__lt=today)
            )
            .exclude(
                Q(appointment_date__gte=today)
                & Q(status__in=["pending", "confirmed", "scheduled"])
            )
            .order_by("-appointment_date", "-appointment_time")
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(
                AppointmentSerializer(page, many=True).data
            )
        return Response(AppointmentSerializer(queryset, many=True).data)

    @action(detail=True, methods=["patch"])
    def reschedule(self, request, pk=None):
        appointment = self.get_object()
        user = request.user

        if appointment.status in ["completed", "cancelled", "no_show"]:
            return Response(
                {"detail": "لا يمكن إعادة جدولة موعد مكتمل أو ملغي مسبقاً."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_date_str = request.data.get("appointment_date")
        new_time_str = request.data.get("appointment_time")
        reason = request.data.get("reason", "")

        if not new_date_str or not new_time_str:
            return Response(
                {
                    "detail": "Both 'appointment_date' and 'appointment_time' are required."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            new_date = datetime.strptime(new_date_str, "%Y-%m-%d").date()
            new_time = (
                datetime.strptime(new_time_str, "%H:%M:%S").time()
                if len(new_time_str) == 8
                else datetime.strptime(new_time_str, "%H:%M").time()
            )
        except ValueError:
            return Response(
                {"detail": "Invalid date or time format. Use YYYY-MM-DD and HH:MM:SS."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if getattr(user, "role", None) == "patient":
            clinic = ClinicProfile.objects.first()
            cutoff_hours = getattr(clinic, "cancellation_cutoff_hours", 24)
            current_apt_dt = datetime.combine(
                appointment.appointment_date, appointment.appointment_time
            )

            if timezone.is_aware(timezone.now()):
                current_apt_dt = timezone.make_aware(
                    current_apt_dt, timezone.get_current_timezone()
                )
                now_dt = timezone.now()
            else:
                now_dt = datetime.now()

            if current_apt_dt - now_dt < timedelta(hours=cutoff_hours):
                return Response(
                    {
                        "code": "CANCELLATION_DEADLINE_PASSED",
                        "detail": f"لا يمكن إعادة جدولة الموعد قبل أقل من {cutoff_hours} ساعة. يرجى التواصل مع العيادة.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        has_conflict = (
            Appointment.objects.filter(
                provider=appointment.provider,
                appointment_date=new_date,
                appointment_time=new_time,
                status__in=["pending", "confirmed", "scheduled"],
            )
            .exclude(id=appointment.id)
            .exists()
        )

        if has_conflict:
            return Response(
                {
                    "code": "SLOT_ALREADY_TAKEN",
                    "detail": "الوقت الجديد المختار محجوز مسبقاً، يرجى اختيار وقت آخر متاح.",
                },
                status=status.HTTP_409_CONFLICT,
            )

        appointment.appointment_date = new_date
        appointment.appointment_time = new_time
        if reason:
            appointment.notes = (
                f"{appointment.notes or ''}\nإعادة جدولة: {reason}".strip()
            )
        appointment.save()

        return Response(
            AppointmentSerializer(appointment).data, status=status.HTTP_200_OK
        )

    @action(detail=True, methods=["patch"], url_path="status")
    def change_status(self, request, pk=None):
        appointment = self.get_object()
        user = request.user
        new_status = request.data.get("status")
        reason = request.data.get("reason", "")

        valid_statuses = ["pending", "confirmed", "completed", "cancelled", "no_show"]
        if new_status not in valid_statuses:
            return Response(
                {"detail": f"Invalid status. Must be one of: {valid_statuses}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        is_patient = getattr(user, "role", None) == "patient"

        if is_patient:
            if new_status != "cancelled":
                return Response(
                    {"detail": "Patients can only cancel their appointments."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            clinic = ClinicProfile.objects.first()
            cutoff_hours = getattr(clinic, "cancellation_cutoff_hours", 24)
            current_apt_dt = datetime.combine(
                appointment.appointment_date, appointment.appointment_time
            )

            if timezone.is_aware(timezone.now()):
                current_apt_dt = timezone.make_aware(
                    current_apt_dt, timezone.get_current_timezone()
                )
                now_dt = timezone.now()
            else:
                now_dt = datetime.now()

            if current_apt_dt - now_dt < timedelta(hours=cutoff_hours):
                return Response(
                    {
                        "code": "CANCELLATION_DEADLINE_PASSED",
                        "detail": f"لا يمكن إلغاء الموعد قبل أقل من {cutoff_hours} ساعة. يرجى التواصل هاتفياً مع العيادة.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if (
            appointment.status in ["completed", "cancelled"]
            and new_status != appointment.status
        ):
            return Response(
                {
                    "code": "INVALID_STATUS_TRANSITION",
                    "detail": f"لا يمكن تغيير حالة موعد بحالته الحالية ({appointment.status}).",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        appointment.status = new_status
        if reason:
            appointment.notes = f"{appointment.notes or ''}\nتحديث الحالة ({new_status}): {reason}".strip()
        appointment.save()

        return Response(
            AppointmentSerializer(appointment).data, status=status.HTTP_200_OK
        )
