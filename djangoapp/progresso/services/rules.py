# djangoapp/progresso/services/rules.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TypedDict

from django.db.models import Sum
from django.db.models.query import QuerySet

from djangoapp.fidelidade.models import MovimentoPontos
from djangoapp.perfil.models import Perfil


class Window(TypedDict, total=False):
    # English comment: Optional time window applied to event-based rules.
    starts_at: Any  # datetime | None
    ends_at: Any  # datetime | None


@dataclass(frozen=True)
class RuleResult:
    achieved: bool
    progress: int
    data: dict[str, Any]


def _norm_str(value: Any) -> str:
    return (value or "").strip()


def _apply_window(qs: QuerySet, window: Window | None) -> QuerySet:
    # English comment: Apply optional time filters for event-based rules.
    if not window:
        return qs

    starts_at = window.get("starts_at")
    ends_at = window.get("ends_at")

    if starts_at:
        qs = qs.filter(criado_em__gte=starts_at)
    if ends_at:
        qs = qs.filter(criado_em__lt=ends_at)

    return qs


def rule_signup(*, user, rule: dict[str, Any]) -> RuleResult:
    return RuleResult(achieved=True, progress=100, data={})


def rule_profile_completed(*, user, rule: dict[str, Any]) -> RuleResult:
    missing: list[str] = []

    if not _norm_str(getattr(user, "first_name", "")):
        missing.append("first_name")
    if not _norm_str(getattr(user, "last_name", "")):
        missing.append("last_name")

    try:
        perfil = Perfil.objects.only("telemovel", "data_nascimento").get(usuario=user)
    except Perfil.DoesNotExist:
        missing.extend(["telemovel", "data_nascimento"])
        return RuleResult(achieved=False, progress=0, data={"missing": missing})

    if not _norm_str(perfil.telemovel):
        missing.append("telemovel")
    if not perfil.data_nascimento:
        missing.append("data_nascimento")

    total = 4
    done = total - len(missing)
    progress = int((done / total) * 100)
    progress = max(0, min(100, progress))

    if missing:
        return RuleResult(achieved=False, progress=progress, data={"missing": missing})

    return RuleResult(achieved=True, progress=100, data={})


def _purchase_qs(user, window: Window | None):
    # English comment: Purchases are CREDIT movements with purchase_total_cents and PURCHASE: code prefix.
    qs = MovimentoPontos.objects.filter(
        utilizador=user,
        status=MovimentoPontos.Status.CONFIRMADO,
        tipo=MovimentoPontos.Tipo.CREDITO,
        purchase_total_cents__isnull=False,
        code__startswith="PURCHASE:",
    )
    return _apply_window(qs, window)


def rule_purchase_count(*, user, rule: dict[str, Any], window: Window | None = None) -> RuleResult:
    min_count = int(rule.get("min", 1))
    min_count = max(1, min_count)

    # English comment: Count purchases by distinct code (code is unique per purchase).
    count = _purchase_qs(user, window).values("code").distinct().count()

    achieved = count >= min_count
    progress = 100 if achieved else int((count / min_count) * 100)
    progress = max(0, min(100, progress))

    data: dict[str, Any] = {"count": count, "min": min_count}
    if window and window.get("starts_at"):
        data["starts_at"] = str(window.get("starts_at"))
    if window and window.get("ends_at"):
        data["ends_at"] = str(window.get("ends_at"))

    return RuleResult(achieved=achieved, progress=progress, data=data)


def rule_lifetime_spend_cents(*, user, rule: dict[str, Any], window: Window | None = None) -> RuleResult:
    min_cents = int(rule.get("min_cents", 1000))  # default 10€
    min_cents = max(1, min_cents)

    agg = _purchase_qs(user, window).aggregate(total=Sum("purchase_total_cents"))
    total = int(agg["total"] or 0)

    achieved = total >= min_cents
    progress = 100 if achieved else int((total / min_cents) * 100)
    progress = max(0, min(100, progress))

    data: dict[str, Any] = {"total_cents": total, "min_cents": min_cents}
    if window and window.get("starts_at"):
        data["starts_at"] = str(window.get("starts_at"))
    if window and window.get("ends_at"):
        data["ends_at"] = str(window.get("ends_at"))

    return RuleResult(achieved=achieved, progress=progress, data=data)