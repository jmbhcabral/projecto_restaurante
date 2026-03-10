# djangoapp/fidelidade/services/purchase_service.py
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from djangoapp.fidelidade.models.legacy_models import Fidelidade
from djangoapp.fidelidade.models.movimento_pontos import MovimentoPontos
from djangoapp.fidelidade.services.loyalty_resolver import resolve_loyalty_context
from djangoapp.progresso.services.engine import evaluate_user_progress
from djangoapp.progresso.services.xp import grant_xp_for_purchase
from djangoapp.utils.scanner_input_interpreter import interpretar_dados

User = get_user_model()


class PurchaseDuplicateError(Exception):
    pass


class PurchaseInvalidQRError(Exception):
    pass


class PurchaseInvalidValorCompraError(Exception):
    pass


class NoFidelidadeError(Exception):
    pass


@dataclass(frozen=True)
class PurchaseResult:
    movement_id: int
    pontos_milli: int
    valor_compra: Decimal
    purchase_total_cents: int
    fidelidade_id: int
    code: str
    xp_granted: bool = False
    xp: int = 0
    level: int | None = None


def money_to_cents(value: str | Decimal) -> int:
    # English comment: Convert "19.90" or Decimal("19.90") -> 1990 safely.
    d = value if isinstance(value, Decimal) else Decimal(value)
    d = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(d * 100)


def calc_points_milli_from_cents_rate_milli(total_cents: int, cashback_rate_milli: int) -> int:
    """
    English comment:
    cashback_rate_milli: 70 => 7.0%
    points_milli = cents * rate_milli / 100

    Example:
      1000 cents * 70 / 100 = 700 milli => 0.700 points
    Half-up rounding for positive ints.
    """
    if total_cents <= 0:
        return 0

    r = int(cashback_rate_milli)
    if r <= 0:
        return 0

    # Defensive clamp (avoid weird config values)
    if r > 1000:  # 100.0%
        r = 1000

    numerator = total_cents * r
    # divide by 100 with half-up rounding
    return (numerator + 50) // 100


def points_milli_to_decimal(pontos_milli: int) -> Decimal:
    # English comment: Convert milli int -> Decimal with 3 decimals (e.g., 700 -> 0.700).
    return (Decimal(int(pontos_milli)) / Decimal("1000")).quantize(Decimal("0.001"))


@transaction.atomic
def register_purchase_staff(
    *,
    target_user: User,
    executed_by: User,
    dados: str | None,
    valor_compra: Decimal | None,
    fidelidade_id: int | None = None,
) -> PurchaseResult:
    # 1) Resolve "program" (legacy Fidelidade) like today
    if fidelidade_id is not None:
        fidelidade = Fidelidade.objects.get(pk=fidelidade_id)
    else:
        perfil = getattr(target_user, "perfil", None)
        tipo_fidelidade = getattr(perfil, "tipo_fidelidade", None) if perfil else None

        if not tipo_fidelidade:
            numero_cliente = getattr(perfil, "numero_cliente", "") if perfil else ""
            raise NoFidelidadeError(f"Cliente {numero_cliente} não tem fidelidade atribuída.")

        fidelidade = tipo_fidelidade

    # 2) Parse purchase value + build idempotency code
    code: str
    compra_val: Decimal

    if dados:
        qr_data = dados.strip()
        if len(qr_data) <= 20:
            raise PurchaseInvalidQRError("Erro ao ler o código QR.")

        parsed = interpretar_dados(qr_data)
        valor = parsed.get("O", "")
        chave_g = parsed.get("G", "")

        if not valor or not chave_g:
            raise PurchaseInvalidQRError("Erro ao ler QR: valor ou chave em falta.")

        try:
            compra_val = Decimal(str(valor).replace(",", "."))
        except Exception:
            raise PurchaseInvalidQRError("Erro ao interpretar o valor da compra no QR.")

        code = f"PURCHASE:QR:{chave_g}"
    else:
        if valor_compra is None:
            raise PurchaseInvalidValorCompraError("Valor da compra em falta.")
        compra_val = Decimal(valor_compra)
        code = f"PURCHASE:MANUAL:{uuid4().hex}"

    compra_val = compra_val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    purchase_total_cents = money_to_cents(compra_val)

    # 3) Resolve effective policy for this user at this moment (plan/window/rules)
    now = timezone.now()
    ctx = resolve_loyalty_context(target_user, now=now)

    cashback_rate_milli = int(ctx.policy.cashback_rate_milli)

    # 4) Calculate points based on policy (NOT on fidelidade.desconto anymore)
    pontos_milli = calc_points_milli_from_cents_rate_milli(purchase_total_cents, cashback_rate_milli)
    pontos_decimal = points_milli_to_decimal(pontos_milli)

    # 5) Create ledger movement with audit fields applied_policy/was_fallback
    try:
        mov = MovimentoPontos.objects.create(
            utilizador=target_user,
            fidelidade=fidelidade,
            tipo=MovimentoPontos.Tipo.CREDITO,
            status=MovimentoPontos.Status.CONFIRMADO,
            pontos_milli=pontos_milli,
            pontos=pontos_decimal,  # optional legacy field
            purchase_total_cents=purchase_total_cents,
            purchase_currency="EUR",
            code=code,
            source=MovimentoPontos.Source.STAFF,
            executed_by=executed_by,
            criado_em=now,
            applied_policy=ctx.policy,
            was_fallback=bool(ctx.was_fallback),
        )
    except IntegrityError:
        raise PurchaseDuplicateError("Uma compra com este código já foi registada.")

    # 6) Touch profile activity
    perfil = target_user.perfil
    perfil.ultima_actividade = now
    perfil.save(update_fields=["ultima_actividade"])

    # 7) Grant XP for this purchase (idempotent by mov.code)
    try:
        xp_result = grant_xp_for_purchase(
            user=target_user,
            purchase_code=mov.code,
            purchase_total_cents=purchase_total_cents,
        )
    except Exception:
        xp_result = {"granted": False, "reason": "xp_error"}

    evaluate_user_progress(user=target_user)

    return PurchaseResult(
        movement_id=mov.id,
        pontos_milli=pontos_milli,
        valor_compra=compra_val,
        purchase_total_cents=purchase_total_cents,
        fidelidade_id=fidelidade.id,
        code=code,
        xp_granted=bool(xp_result.get("granted")),
        xp=int(xp_result.get("xp", 0)),
        level=int(xp_result.get("new_level", 0)),
    )