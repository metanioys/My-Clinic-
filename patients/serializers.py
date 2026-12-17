from rest_framework import serializers
from .models import Patient


class PatientSerializer(serializers.ModelSerializer):
    externalId = serializers.CharField(source="id", read_only=True)
    photoUrl = serializers.URLField(source="photo_url", allow_null=True, required=False)
    contact = serializers.SerializerMethodField()
    emergency = serializers.SerializerMethodField()

    class Meta:
        model = Patient
        fields = [
            "id",
            "externalId",
            "name",
            "age",
            "gender",
            "photoUrl",
            "contact",
            "emergency",
            "notes",
            "created_at",
        ]
        read_only_fields = ("id", "externalId", "created_at")

    def get_contact(self, obj):
        return {
            "phone": obj.contact_phone,
            "email": obj.contact_email,
            "address": obj.contact_address,
        }

    def get_emergency(self, obj):
        return {
            "name": obj.emc_name,
            "phone": obj.emc_phone,
            "relationship": obj.emc_relationship,
        }

    def create(self, validated_data):
        request = self.context.get("request")
        owner = request.user if request else None

        contact = self.initial_data.get("contact", {}) or {}
        emergency = self.initial_data.get("emergency", {}) or {}

        return Patient.objects.create(
            owner=owner,
            name=validated_data["name"],
            age=validated_data["age"],
            gender=validated_data["gender"],
            photo_url=validated_data.get("photo_url"),
            notes=validated_data.get("notes"),
            contact_phone=contact.get("phone"),
            contact_email=contact.get("email"),
            contact_address=contact.get("address"),
            emc_name=emergency.get("name"),
            emc_phone=emergency.get("phone"),
            emc_relationship=emergency.get("relationship"),
        )

    def update(self, instance, validated_data):
        contact = self.initial_data.get("contact", {}) or {}

        instance.name = validated_data.get("name", instance.name)
        instance.age = validated_data.get("age", instance.age)
        instance.gender = validated_data.get("gender", instance.gender)
        instance.photo_url = validated_data.get("photo_url", instance.photo_url)
        instance.notes = validated_data.get("notes", instance.notes)

        if contact and "phone" in contact:
            instance.contact_phone = contact.get("phone")

        instance.save()
        return instance