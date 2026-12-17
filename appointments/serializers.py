from django.utils import timezone
from rest_framework import serializers

from .models import (
    Appointment,
    AppointmentType,
    ClinicHoliday,
    ClinicProfile,
    Location,
    Provider,
    WorkingHour,
)


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = [
            'id',
            'name',
            'address',
            'city',
            'state',
            'zip_code',
            'phone',
        ]


class ProviderSerializer(serializers.ModelSerializer):
    locations = LocationSerializer(many=True, read_only=True)

    class Meta:
        model = Provider
        fields = [
            'id',
            'name',
            'specialty',
            'phone',
            'email',
            'bio',
            'locations',
        ]


class AppointmentTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppointmentType
        fields = [
            'id',
            'name_ar',
            'name_en',
            'description_ar',
            'description_en',
            'duration_minutes',
            'buffer_before_min',
            'buffer_after_min',
            'price',
            'currency',
            'is_active',
            'allow_patient_booking',
        ]


class WorkingHourSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkingHour
        fields = [
            'day_of_week',
            'day_code',
            'is_working_day',
            'start_time',
            'end_time',
            'break_start',
            'break_end',
        ]


class ClinicHolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = ClinicHoliday
        fields = [
            'id',
            'title',
            'start_date',
            'end_date',
            'notes',
        ]


class ClinicPublicProfileSerializer(serializers.ModelSerializer):
    working_hours = WorkingHourSerializer(many=True, read_only=True)
    holidays = ClinicHolidaySerializer(many=True, read_only=True)

    class Meta:
        model = ClinicProfile
        fields = [
            'clinic_name_ar',
            'clinic_name_en',
            'doctor_name_ar',
            'doctor_name_en',
            'bio_ar',
            'bio_en',
            'country',
            'city',
            'address_ar',
            'address_en',
            'phone',
            'whatsapp',
            'email',
            'map_url',
            'latitude',
            'longitude',
            'timezone',
            'cancellation_cutoff_hours',
            'working_hours',
            'holidays',
        ]


class AppointmentSerializer(serializers.ModelSerializer):
    provider_specialty = serializers.CharField(source='provider.specialty', read_only=True)
    type_name = serializers.CharField(source='appointment_type.name', read_only=True)
    patient_age = serializers.IntegerField(source='patient.age', read_only=True)
    patient_gender = serializers.CharField(source='patient.gender', read_only=True)

    provider_name = serializers.SerializerMethodField()
    location_name = serializers.SerializerMethodField()
    location_address = serializers.SerializerMethodField()

    patient_name = serializers.SerializerMethodField()
    patient_phone = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            'id',
            'patient',
            'patient_name',
            'patient_phone',
            'provider',
            'appointment_type',
            'location',
            'appointment_date',
            'appointment_time',
            'status',
            'notes',
            'provider_name',
            'provider_specialty',
            'type_name',
            'location_name',
            'location_address',
            'patient_age',
            'patient_gender',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']

    def get_provider_name(self, obj):
        clinic = ClinicProfile.objects.first()
        if clinic and clinic.doctor_name_ar:
            return clinic.doctor_name_ar
        return obj.provider.name if obj.provider else ""

    def get_location_name(self, obj):
        clinic = ClinicProfile.objects.first()
        if clinic and clinic.clinic_name_ar:
            return clinic.clinic_name_ar
        return obj.location.name if obj.location else ""

    def get_location_address(self, obj):
        clinic = ClinicProfile.objects.first()
        if clinic and clinic.address_ar:
            return clinic.address_ar
        return obj.location.address if obj.location else ""

    def get_patient_name(self, obj):
        return obj.patient_name or (obj.patient.name if obj.patient else "")

    def get_patient_phone(self, obj):
        return obj.patient_phone or (getattr(obj.patient, 'contact_phone', '') if obj.patient else "")

class AppointmentCreateSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    patient_phone = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = Appointment
        fields = [
            'patient',
            'patient_name',
            'patient_phone',
            'provider',
            'appointment_type',
            'location',
            'appointment_date',
            'appointment_time',
            'notes',
        ]

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, 'copy') else dict(data)

        phone_keys = ['patient_phone', 'patientPhone', 'phone', 'phoneNumber', 'phone_number', 'mobile', 'contact_phone']
        for key in phone_keys:
            if key in data and data[key]:
                data['patient_phone'] = str(data[key]).strip()
                break

        name_keys = ['patient_name', 'patientName', 'name']
        for key in name_keys:
            if key in data and data[key]:
                data['patient_name'] = str(data[key]).strip()
                break

        return super().to_internal_value(data)

    def validate_appointment_date(self, value):
        if value < timezone.now().date():
            raise serializers.ValidationError("Appointment date cannot be in the past")
        return value