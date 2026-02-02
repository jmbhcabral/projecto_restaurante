# djangoapp/fidelidade/services/purchase_service.py
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from djangoapp.fidelidade.models import Fidelidade, MovimentoPontos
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


def money_to_cents(value: str | Decimal) -> int:
    # English comment: Convert "19.90" or Decimal("19.90") -> 1990 safely.
    d = value if isinstance(value, Decimal) else Decimal(value)
    d = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(d * 100)


def calc_points_milli_from_cents(total_cents: int, desconto_percent: int) -> int:
    """
    English comment:
    Points rule: points = euros * desconto/100
    Store points as milli-units (x1000).
    Since euros = cents/100:
      pontos_milli = cents * desconto / 10
    Use integer rounding (half up) for safety.
    """
    if total_cents <= 0:
        return 0

    d = int(desconto_percent)
    if d <= 0:
        return 0

    # Defensive clamp (avoid weird config values)
    if d > 100:
        d = 100

    numerator = total_cents * d
    return (numerator + 5) // 10  # half-up for positive ints


def points_milli_to_decimal(pontos_milli: int) -> Decimal:
    # English comment: Convert milli int -> Decimal with 3 decimals (e.g., 1990 -> 1.990).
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
    if fidelidade_id is not None:
        fidelidade = Fidelidade.objects.get(pk=fidelidade_id)
    else:
        perfil = getattr(target_user, "perfil", None)
        tipo_fidelidade = getattr(perfil, "tipo_fidelidade", None) if perfil else None

        if not tipo_fidelidade:
            numero_cliente = getattr(perfil, "numero_cliente", "") if perfil else ""
            raise NoFidelidadeError(f"Cliente {numero_cliente} não tem fidelidade atribuída.")

        fidelidade = tipo_fidelidade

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

    pontos_milli = calc_points_milli_from_cents(purchase_total_cents, fidelidade.desconto)
    pontos_decimal = points_milli_to_decimal(pontos_milli)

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
            criado_em=timezone.now(),
        )
    except IntegrityError:
        raise PurchaseDuplicateError("Uma compra com este código já foi registada.")

    perfil = target_user.perfil
    perfil.ultima_actividade = timezone.now()
    perfil.save(update_fields=["ultima_actividade"])

    return PurchaseResult(
        movement_id=mov.id,
        pontos_milli=pontos_milli,
        valor_compra=compra_val,
        purchase_total_cents=purchase_total_cents,
        fidelidade_id=fidelidade.id,
        code=code,
    )