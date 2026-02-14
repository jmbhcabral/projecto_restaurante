# djangoapp/fidelidade/utils/academic_year.py
from __future__ import annotations

from datetime import datetime

from django.utils import timezone


def next_august_31(now: datetime | None = None) -> datetime:
    """
    Return the next 31/08 23:59:59 in the user's timezone (Europe/Lisbon assumed by server settings).
    If today is after 31/08 of the current year, return 31/08 of next year.
    """
    now = now or timezone.now()
    year = now.year

    target = timezone.make_aware(datetime(year, 8, 31, 23, 59, 59), timezone.get_current_timezone())
    if now <= target:
        return target

    target_next = timezone.make_aware(datetime(year + 1, 8, 31, 23, 59, 59), timezone.get_current_timezone())
    return target_next