# appointments/admin.py
from django.contrib import admin
from .models import Provider, Location, AppointmentType, Appointment, ClinicProfile, WorkingHour, ClinicHoliday

admin.site.register(ClinicProfile)
admin.site.register(WorkingHour)
admin.site.register(ClinicHoliday)

@admin.register(AppointmentType)
class AppointmentTypeAdmin(admin.ModelAdmin):
    list_display = [
        'id',
        'name_ar',
        'name_en',
        'duration_minutes',
        'price',
        'currency',
        'is_active',
        'allow_patient_booking',
    ]
    search_fields = ['name_ar', 'name_en']
    list_filter = ['is_active', 'allow_patient_booking']


@admin.register(Provider)
class ProviderAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'specialty', 'phone', 'email']
    search_fields = ['name', 'specialty']


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'city', 'state', 'phone']
    filter_horizontal = ['providers']

@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'patient_name', 'patient_phone', 'patient', 'provider', 'appointment_type',
        'appointment_date', 'appointment_time', 'status'
    ]
    search_fields = ['patient_name', 'patient_phone', 'patient__name']
    list_filter = ['status', 'appointment_date']