# djangoapp/perfil/api/serializers/idempotent_token_refresh.py
from __future__ import annotations

import hashlib
import time
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer

from djangoapp.perfil.models import RefreshRotationReplay

GRACE_SECONDS = 10  # keep result for a very short window
POLL_TOTAL_MS = 2500  # how long followers wait for the leader
POLL_SLEEP_MS = 75


def refresh_fingerprint(refresh: str) -> str:
    return hashlib.sha256(refresh.encode("utf-8")).hexdigest()[:24]


class IdempotentTokenRefreshSerializer(TokenRefreshSerializer):
    """
    Makes refresh endpoint idempotent for a short grace window, so concurrent
    refresh attempts with the same token reuse the first rotation result.
    """

    def validate(self, attrs):
        refresh = attrs.get("refresh")
        if not refresh:
            # Keep SimpleJWT behavior
            return super().validate(attrs)

        fp = refresh_fingerprint(refresh)
        now = timezone.now()

        # Best-effort cleanup (keeps table small without a cron job).
        # low-volume endpoint, acceptable overhead.
        RefreshRotationReplay.cleanup_expired(now=now)

        # Try to create the inflight row (leader election)
        leader_created = False
        try:
            with transaction.atomic():
                obj, created = RefreshRotationReplay.objects.get_or_create(
                    fingerprint=fp,
                    defaults={
                        "status": RefreshRotationReplay.STATUS_INFLIGHT,
                        "expires_at": now + timedelta(seconds=GRACE_SECONDS),
                    },
                )

                # If the record exists but is expired, replace it.
                if not created and obj.expires_at <= now:
                    obj.delete()
                    obj, created = RefreshRotationReplay.objects.get_or_create(
                        fingerprint=fp,
                        defaults={
                            "status": RefreshRotationReplay.STATUS_INFLIGHT,
                            "expires_at": now + timedelta(seconds=GRACE_SECONDS),
                        },
                    )

                # If already succeeded, reuse immediately.
                if not created and obj.status == RefreshRotationReplay.STATUS_SUCCESS and obj.access:
                    data = {"access": obj.access}
                    if obj.refresh:
                        data["refresh"] = obj.refresh
                    return data

                leader_created = created
        except IntegrityError:
            # Another request won the race; treat as follower.
            leader_created = False

        # Leader path: perform real refresh once, then store result briefly.
        if leader_created:
            try:
                data = super().validate(attrs)
            except TokenError as e:
                # If refresh fails, remove the lock so future attempts can proceed.
                RefreshRotationReplay.objects.filter(fingerprint=fp).delete()
                raise InvalidToken(e.args[0])

            RefreshRotationReplay.objects.filter(fingerprint=fp).update(
                status=RefreshRotationReplay.STATUS_SUCCESS,
                access=data.get("access", ""),
                refresh=data.get("refresh", "") or "",
                expires_at=timezone.now() + timedelta(seconds=GRACE_SECONDS),
            )
            return data

        # Follower path: wait briefly for leader to finish and reuse stored result.
        deadline = time.monotonic() + (POLL_TOTAL_MS / 1000.0)
        while time.monotonic() < deadline:
            obj = RefreshRotationReplay.objects.filter(fingerprint=fp).first()
            if not obj:
                break
            if obj.expires_at <= timezone.now():
                break
            if obj.status == RefreshRotationReplay.STATUS_SUCCESS and obj.access:
                data = {"access": obj.access}
                if obj.refresh:
                    data["refresh"] = obj.refresh
                return data
            time.sleep(POLL_SLEEP_MS / 1000.0)

        # Fallback: last resort - try normal refresh.
        #  Should be rare; polling covers the common concurrency case.
        return super().validate(attrs)