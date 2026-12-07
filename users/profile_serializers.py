from rest_framework import serializers
from .models import User


class CustomerProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            'id',
            'email',
            'full_name',
            'phone_number',
            'profile_image',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'email',
            'created_at',
        ]