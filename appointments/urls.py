from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AppointmentTypeViewSet,
    AppointmentViewSet,
    AvailableSlotsView,
    ClinicBookingReadinessView,
    ClinicHolidayViewSet,
    ClinicPublicProfileView,
    ClinicSettingsView,
    LocationViewSet,
    ProviderViewSet,
    WorkingHoursBulkView,
)

router = DefaultRouter()
router.register(r'appointments', AppointmentViewSet, basename='appointment')
router.register(r'providers', ProviderViewSet, basename='provider')
router.register(r'locations', LocationViewSet, basename='location')
router.register(r'appointment-types', AppointmentTypeViewSet, basename='appointmenttype')
router.register(r'clinic/holidays', ClinicHolidayViewSet, basename='clinicholiday')

urlpatterns = [
    path('clinic/public-profile/', ClinicPublicProfileView.as_view(), name='clinic-public-profile'),
    path('clinic/settings/', ClinicSettingsView.as_view(), name='clinic-settings'),
    path('clinic/working-hours/', WorkingHoursBulkView.as_view(), name='clinic-working-hours'),
    path('clinic/booking-readiness/', ClinicBookingReadinessView.as_view(), name='clinic-booking-readiness'),
    path('appointments/available-slots/', AvailableSlotsView.as_view(), name='appointments-available-slots'),
    path('', include(router.urls)),
]