# djangoapp/fidelidade/api/utils.py
from __future__ import annotations

from django.contrib.auth import get_user_model

from djangoapp.fidelidade.services.user_lookup_service import find_user_by_query

User = get_user_model()


def resolve_target_user(*, q: str | None, user_id: int | None):
    if user_id:
        return User.objects.filter(pk=user_id).first()

    if q:
        hit = find_user_by_query(q)
        return hit.user

    return None