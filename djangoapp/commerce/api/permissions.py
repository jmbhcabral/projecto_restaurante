# djangoapp/commerce/api/permissions.py
from __future__ import annotations

from rest_framework.permissions import BasePermission


class IsCartOwner(BasePermission):
    """
    Verifica se o usuário é o proprietário do carrinho.
    Autenticado: cart.user deve corresponder ao usuário
    Anônimo: cart.session_key deve corresponder à sessão
    """
    def has_object_permission(self, request, view, obj) -> bool:
        if getattr(obj, "user_id", None) and request.user.is_authenticated:
            return obj.user_id == request.user.id

        if not request.session.session_key:
            request.session.save()

        session_key = request.session.session_key or ""
        return bool(obj.session_key) and obj.session_key == session_key


class IsAccessRestricted(BasePermission):
    # Only users in acesso_restrito group can access admin endpoints
    message = "Sem permissões."

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not user or not user.is_authenticated:
            return False
        return user.groups.filter(name="acesso_restrito").exists()