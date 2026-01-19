# djangoapp/perfil/api/views/password_change.py
from __future__ import annotations

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from djangoapp.perfil.api.serializers.password_change import PasswordChangeSerializer


class PasswordChangeApiView(APIView):
    """
    POST /api/auth/password/change/
    Body: { "current_password": "...", "new_password": "...", "new_password_confirm": "..." }
    """
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_change_password"

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])

        # BFF will clear cookies and force re-login
        return Response({"detail": "Password alterada com sucesso."}, status=status.HTTP_200_OK)