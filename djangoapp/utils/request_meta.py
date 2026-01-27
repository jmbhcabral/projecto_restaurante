# djangoapp/utils/request_meta.py
from __future__ import annotations

from typing import Optional


def get_client_ip(request) -> Optional[str]:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


def get_user_agent(request) -> Optional[str]:
    ua = request.META.get("HTTP_USER_AGENT")
    return (ua[:255] if ua else None)