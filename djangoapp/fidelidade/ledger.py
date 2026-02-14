from __future__ import annotations

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, Any, cast

from django.apps import apps
from django.db.models import Max, Q, Sum
from django.utils import timezone

if TYPE_CHECKING:
    from djangoapp.fidelidade.models.movimento_pontos import (
        MovimentoPontos as MovimentoPontosModel,
    )
else:
    MovimentoPontosModel = Any  # type: ignore[misc,assignment]


def _get_movimento_model() -> type["MovimentoPontosModel"]:
    """
    Evita import circular: em vez de `from djangoapp.fidelidade.models import MovimentoPontos`,
    usamos apps.get_model, mas mantendo typing para o mypy.
    """
    return cast(type["MovimentoPontosModel"], apps.get_model("fidelidade", "MovimentoPontos"))


def _decimal_points_to_milli(value: Decimal) -> int:
    # English comment: Convert Decimal points (3dp) -> milli integer safely.
    d = Decimal(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    return int(d * 1000)


def _sum_points_milli(qs, *, filter_q: Q) -> int:
    """
    English comment:
    Sum points in milli-units, supporting both:
    - new field: pontos_milli (int)
    - legacy field: pontos (Decimal, 3dp), only when pontos_milli is NULL
    """
    # New data (fast path)
    new_sum = (
        qs.filter(filter_q, pontos_milli__isnull=False)
        .aggregate(total=Sum("pontos_milli"))
        .get("total")
        or 0
    )

    # Legacy data (fallback)
    legacy_sum_dec = (
        qs.filter(filter_q, pontos_milli__isnull=True)
        .aggregate(total=Sum("pontos"))
        .get("total")
        or Decimal("0")
    )

    legacy_sum_milli = _decimal_points_to_milli(Decimal(legacy_sum_dec))
    return int(new_sum) + int(legacy_sum_milli)


def get_ledger_balance_milli(utilizador, fidelidade=None) -> int:
    """
    Saldo de pontos (milli-pontos) baseado apenas no ledger:
    (CREDITO + AJUSTE) - (DEBITO_RES + DEBITO_EXP)
    """
    MovimentoPontosCls = _get_movimento_model()
    MovimentoPontos = MovimentoPontosCls

    qs = MovimentoPontosCls.objects.filter(
        utilizador=utilizador,
        status=MovimentoPontos.Status.CONFIRMADO,
    )
    if fidelidade is not None:
        qs = qs.filter(fidelidade=fidelidade)

    creditos = _sum_points_milli(
        qs,
        filter_q=Q(tipo__in=[MovimentoPontos.Tipo.CREDITO, MovimentoPontos.Tipo.AJUSTE]),
    )
    debitos = _sum_points_milli(
        qs,
        filter_q=Q(tipo__in=[MovimentoPontos.Tipo.DEBITO_RES, MovimentoPontos.Tipo.DEBITO_EXP]),
    )

    return creditos - debitos


def get_today_credited_points_milli(utilizador, fidelidade=None) -> int:
    """
    Pontos adicionados HOJE (milli-pontos, movimentos CREDITO).
    """
    MovimentoPontosCls = _get_movimento_model()
    MovimentoPontos = MovimentoPontosCls
    hoje = timezone.localdate()

    qs = MovimentoPontosCls.objects.filter(
        utilizador=utilizador,
        status=MovimentoPontos.Status.CONFIRMADO,
        tipo=MovimentoPontos.Tipo.CREDITO,
        criado_em__date=hoje,
    )
    if fidelidade is not None:
        qs = qs.filter(fidelidade=fidelidade)

    return _sum_points_milli(qs, filter_q=Q())  # already filtered qs


def get_available_points_milli(utilizador, fidelidade=None) -> int:
    """
    Pontos disponíveis (milli-pontos):
    saldo total - pontos ganhos hoje.
    """
    saldo_total = get_ledger_balance_milli(utilizador, fidelidade=fidelidade)
    hoje_indisponivel = get_today_credited_points_milli(utilizador, fidelidade=fidelidade)
    return saldo_total - hoje_indisponivel


def get_last_purchase_dt(utilizador, fidelidade=None):
    """
    Última compra relevante para expiração.
    (movimentos de tipo CREDITO)
    """
    MovimentoPontosCls = _get_movimento_model()
    MovimentoPontos = MovimentoPontosCls

    qs = MovimentoPontosCls.objects.filter(
        utilizador=utilizador,
        status=MovimentoPontos.Status.CONFIRMADO,
        tipo=MovimentoPontos.Tipo.CREDITO,
    )
    if fidelidade is not None:
        qs = qs.filter(fidelidade=fidelidade)

    return qs.aggregate(last=Max("criado_em"))["last"]


def get_expiry_date(utilizador, dias_inatividade=45, fidelidade=None):
    """
    Data em que expira o saldo por inatividade.
    """
    last = get_last_purchase_dt(utilizador, fidelidade=fidelidade)
    if not last:
        return None

    last_date = timezone.localtime(last).date()
    return last_date + timedelta(days=dias_inatividade)


def get_days_to_expiry(utilizador, dias_inatividade=45, fidelidade=None):
    """
    Número de dias até os pontos expirarem.
    """
    expiry_date = get_expiry_date(utilizador, dias_inatividade, fidelidade)
    if not expiry_date:
        return None

    today = timezone.localdate()
    return (expiry_date - today).days


def get_movimentos_pontos_milli(utilizador):
    """
    Lista de movimentos de pontos para um utilizador (v2, milli-first).

    IMPORTANT:
    - returns data ISO datetime (com hora)
    - returns pontos_milli (signed int)
    - returns pontos (string X.YYY)
    - includes purchase snapshot (purchase_total_cents, purchase_currency)
    """
    MovimentoPontosCls = _get_movimento_model()
    MovimentoPontos = MovimentoPontosCls

    qs = (
        MovimentoPontosCls.objects.filter(
            utilizador=utilizador,
            status=MovimentoPontos.Status.CONFIRMADO,
            tipo__in=[
                MovimentoPontos.Tipo.CREDITO,
                MovimentoPontos.Tipo.DEBITO_RES,
                MovimentoPontos.Tipo.DEBITO_EXP,
                MovimentoPontos.Tipo.AJUSTE,
            ],
        )
        .select_related("executed_by", "applied_policy")
        .order_by("-criado_em")
    )

    movimentos: list[dict[str, object]] = []
    today = timezone.localdate()

    for movimento_raw in qs:
        movimento = cast("MovimentoPontosModel", movimento_raw)
        criado_em_local = timezone.localtime(movimento.criado_em)

        disponivel_amanha = (
            movimento.tipo == MovimentoPontos.Tipo.CREDITO
            and criado_em_local.date() == today
        )
        expirado = movimento.tipo == MovimentoPontos.Tipo.DEBITO_EXP

        # Unified points in milli (unsigned stored in model)
        milli_unsigned = movimento.get_pontos_milli()

        # Sign for debits in output
        is_debit = movimento.tipo in (
            MovimentoPontos.Tipo.DEBITO_EXP,
            MovimentoPontos.Tipo.DEBITO_RES,
        )
        pontos_milli_signed = (-1 if is_debit else 1) * int(milli_unsigned)

        # Display "X.YYY" without floats
        abs_milli = abs(pontos_milli_signed)
        inteiro = abs_milli // 1000
        frac = abs_milli % 1000
        pontos_display = (
            f"-{inteiro}.{frac:03d}" if pontos_milli_signed < 0 else f"{inteiro}.{frac:03d}"
        )

        executed_by_label = None
        if getattr(movimento, "executed_by_id", None):
            u = movimento.executed_by
            executed_by_label = (
                u.get_full_name()
                or getattr(u, "username", None)
                or getattr(u, "email", None)
            )

        movimentos.append(
            {
                "data": criado_em_local.isoformat(),
                "tipo": movimento.get_tipo_display(),
                "pontos_milli": pontos_milli_signed,
                "pontos": pontos_display,
                "cor": "orange"
                if disponivel_amanha
                else "red"
                if expirado
                else "green"
                if movimento.tipo == MovimentoPontos.Tipo.CREDITO
                else "blue",
                "disponivel_amanha": disponivel_amanha,
                "expirado": expirado,
                "source": (movimento.source or "SYSTEM"),
                "executed_by": executed_by_label,
                "executed_by_id": movimento.executed_by_id,
                "is_legacy": bool(getattr(movimento, "is_legacy", False)),
                "code": movimento.code,
                "movement_id": movimento.id,
                "fidelidade_id": movimento.fidelidade_id,
                "purchase_total_cents": getattr(movimento, "purchase_total_cents", None),
                "purchase_currency": getattr(movimento, "purchase_currency", None),
                "applied_policy_code": getattr(getattr(movimento, "applied_policy", None), "code", None),
                "applied_policy_title": getattr(getattr(movimento, "applied_policy", None), "title", None),
                "was_fallback": bool(getattr(movimento, "was_fallback", False)),
                # Se quiseres default "EUR" quando há cents:
                # "purchase_currency": (
                #     getattr(movimento, "purchase_currency", None)
                #     or ("EUR" if getattr(movimento, "purchase_total_cents", None) is not None else None)
                # ),
            }
        )

    return movimentos


def get_movimentos_pontos(utilizador):
    """
    Wrapper para compatibilidade.
    Mantém o nome antigo, mas devolve a versão milli-first.
    """
    return get_movimentos_pontos_milli(utilizador)


# --- Backward-compatible wrappers (keep old imports working) ---

def get_ledger_balance(utilizador, fidelidade=None):
    milli = get_ledger_balance_milli(utilizador, fidelidade=fidelidade)
    return Decimal(milli) / Decimal("1000")


def get_today_credited_points(utilizador, fidelidade=None):
    milli = get_today_credited_points_milli(utilizador, fidelidade=fidelidade)
    return Decimal(milli) / Decimal("1000")


def get_available_points(utilizador, fidelidade=None):
    milli = get_available_points_milli(utilizador, fidelidade=fidelidade)
    return Decimal(milli) / Decimal("1000")