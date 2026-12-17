from django.conf import settings
from django.db import models


class Patient(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="patients"
    )

    name = models.CharField(max_length=120)
    age = models.PositiveSmallIntegerField()
    gender = models.CharField(max_length=20)
    photo_url = models.URLField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)

    contact_phone = models.CharField(max_length=32, blank=True, null=True)
    contact_email = models.EmailField(blank=True, null=True)
    contact_address = models.CharField(max_length=256, blank=True, null=True)

    emc_name = models.CharField(max_length=120, blank=True, null=True)
    emc_phone = models.CharField(max_length=32, blank=True, null=True)
    emc_relationship = models.CharField(max_length=64, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.gender})"