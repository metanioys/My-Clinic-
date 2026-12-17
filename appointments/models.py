# appointments/models.py
from django.db import models
from patients.models import Patient


class Provider(models.Model):
    name = models.CharField(max_length=200)
    specialty = models.CharField(max_length=200)
    phone = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    bio = models.TextField(blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Dr. {self.name}"
    
    class Meta:
        ordering = ['name']


class Location(models.Model):
    name = models.CharField(max_length=200)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2)
    zip_code = models.CharField(max_length=10)
    phone = models.CharField(max_length=20, blank=True, null=True)
    providers = models.ManyToManyField(Provider, related_name='locations', blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.name
    
    class Meta:
        ordering = ['name']


class ClinicProfile(models.Model):
    clinic_name_ar = models.CharField(max_length=200, default="عيادة دنتال كير التخصصية")
    clinic_name_en = models.CharField(max_length=200, blank=True, null=True, default="Dental Care Clinic")
    doctor_name_ar = models.CharField(max_length=150, default="د. طارق السعيد")
    doctor_name_en = models.CharField(max_length=150, blank=True, null=True, default="Dr. Tarek Al-Saeed")
    bio_ar = models.TextField(blank=True, null=True)
    bio_en = models.TextField(blank=True, null=True)
    
    country = models.CharField(max_length=100, default="المملكة العربية السعودية")
    city = models.CharField(max_length=100, default="الرياض")
    address_ar = models.CharField(max_length=255, default="حي النخيل، طريق الإمام سعود")
    address_en = models.CharField(max_length=255, blank=True, null=True, default="Al-Nakheel Dist., Imam Saud Rd.")
    
    phone = models.CharField(max_length=30, blank=True, null=True)
    whatsapp = models.CharField(max_length=30, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    
    map_url = models.URLField(blank=True, null=True)
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)
    
    timezone = models.CharField(max_length=50, default="Asia/Riyadh")
    cancellation_cutoff_hours = models.PositiveIntegerField(default=24)
    is_setup_completed = models.BooleanField(default=True)
    
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.clinic_name_ar


class WorkingHour(models.Model):
    clinic = models.ForeignKey(ClinicProfile, on_delete=models.CASCADE, related_name='working_hours')
    day_of_week = models.IntegerField(help_text="0=Sun, 1=Mon, ..., 6=Sat")
    day_code = models.CharField(max_length=3, help_text="SUN, MON, TUE...")
    is_working_day = models.BooleanField(default=True)
    start_time = models.TimeField(blank=True, null=True)
    end_time = models.TimeField(blank=True, null=True)
    break_start = models.TimeField(blank=True, null=True)
    break_end = models.TimeField(blank=True, null=True)

    class Meta:
        ordering = ['day_of_week']

    def __str__(self):
        return f"{self.day_code} ({'Open' if self.is_working_day else 'Closed'})"


class ClinicHoliday(models.Model):
    clinic = models.ForeignKey(ClinicProfile, on_delete=models.CASCADE, related_name='holidays')
    title = models.CharField(max_length=150)
    start_date = models.DateField()
    end_date = models.DateField()
    notes = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ['start_date']


class AppointmentType(models.Model):
    name_ar = models.CharField(max_length=200, default="")
    name_en = models.CharField(max_length=200, blank=True, null=True)
    description_ar = models.TextField(blank=True, null=True)
    description_en = models.TextField(blank=True, null=True)
    
    duration_minutes = models.IntegerField(default=30)
    buffer_before_min = models.IntegerField(default=0)
    buffer_after_min = models.IntegerField(default=10)
    
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    currency = models.CharField(max_length=10, default="SAR")
    
    is_active = models.BooleanField(default=True)
    allow_patient_booking = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def name(self):
        """توافق عكسي مع أي كود قديم ينادي .name"""
        return self.name_ar or self.name_en or "Service"

    def __str__(self):
        return self.name_ar or "Service"
    
    class Meta:
        ordering = ['id']

class Appointment(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
        ('no_show', 'No Show'),
        ('scheduled', 'Scheduled'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='appointments')
    
    # حقول بيانات الاتصال الخاصة بهذا الموعد فقط
    patient_name = models.CharField(max_length=150, blank=True, null=True)
    patient_phone = models.CharField(max_length=32, blank=True, null=True)
    
    provider = models.ForeignKey(Provider, on_delete=models.CASCADE, related_name='appointments')
    appointment_type = models.ForeignKey(AppointmentType, on_delete=models.CASCADE, related_name='appointments')
    location = models.ForeignKey(Location, on_delete=models.CASCADE, related_name='appointments')
    appointment_date = models.DateField()
    appointment_time = models.TimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    notes = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['-appointment_date', '-appointment_time']
        indexes = [
            models.Index(fields=['patient', 'appointment_date']),
            models.Index(fields=['provider', 'appointment_date']),
        ]

    def save(self, *args, **kwargs):
        if not self.patient_name and self.patient_id:
            self.patient_name = self.patient.name
        if not self.patient_phone and self.patient_id:
            self.patient_phone = getattr(self.patient, 'contact_phone', '') or ''
        super().save(*args, **kwargs)

    def __str__(self):
        name = self.patient_name or str(self.patient)
        return f"{name} - {self.provider} on {self.appointment_date}"