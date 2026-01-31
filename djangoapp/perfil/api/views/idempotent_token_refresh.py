# djangoapp/perfil/api/views/idempotent_token_refresh.py
from __future__ import annotations

from rest_framework_simplejwt.views import TokenRefreshView

from djangoapp.perfil.api.serializers.idempotent_token_refresh import (
    IdempotentTokenRefreshSerializer,
)


class IdempotentTokenRefreshView(TokenRefreshView):
    """
    Uses an idempotent serializer so concurrent refresh requests share the same result.
    """

    serializer_class = IdempotentTokenRefreshSerializer
    throttle_scope = "auth_refresh"