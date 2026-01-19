# djangoapp/perfil/api/serializers/password_change.py
from __future__ import annotations

from django.contrib.auth import password_validation
from rest_framework import serializers


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)
    new_password_confirm = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)

    def validate(self, attrs):
        request = self.context["request"]
        user = request.user

        # re-auth step (verify current password)
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError({"current_password": "Password atual incorreta."})

        # ensure new passwords match
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "As passwords não coincidem."})

        # enforce Django password validators
        password_validation.validate_password(attrs["new_password"], user=user)

        return attrs