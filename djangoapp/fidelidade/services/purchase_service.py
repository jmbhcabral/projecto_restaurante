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
    pontos_adicionados: Decimal
    valor_compra: Decimal
    fidelidade_id: int
    code: str

def money_to_cents(value: str) -> int:
    # Convert "19.90" -> 1990 safely.
    d = Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(d * 100)

def _calc_points(valor_compra: Decimal, desconto: int) -> Decimal:
    # Same business rule you have today (keep behaviour consistent)
    # points = valor_compra * desconto / 100
    return (valor_compra * Decimal(desconto) / Decimal("100")).quantize(Decimal("0.01"))


@transaction.atomic
def register_purchase_staff(
    *,
    target_user: User,
    executed_by: User,  # NEW
    dados: str | None,
    valor_compra: Decimal | None,
    fidelidade_id: int | None = None,
) -> PurchaseResult:
    # Determine fidelidade
    # fidelidade: Fidelidade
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
            compra_val = Decimal(str(valor))
        except Exception:
            raise PurchaseInvalidQRError("Erro ao interpretar o valor da compra no QR.")

        code = f"PURCHASE:QR:{chave_g}"

    else:
        # Manual flow
        if valor_compra is None:
            raise PurchaseInvalidValorCompraError("Valor da compra em falta.")
        compra_val = Decimal(valor_compra)

        code = f"PURCHASE:MANUAL:{uuid4().hex}"

    pontos = _calc_points(compra_val, fidelidade.desconto)

    purchase_total_cents = money_to_cents(compra_val)

    try:
        mov = MovimentoPontos.objects.create(
            utilizador=target_user,
            fidelidade=fidelidade,
            tipo=MovimentoPontos.Tipo.CREDITO,
            status=MovimentoPontos.Status.CONFIRMADO,
            pontos=pontos,
            purchase_total_cents=purchase_total_cents,
            purchase_currency="EUR",
            code=code,
            source=MovimentoPontos.Source.STAFF,
            executed_by=executed_by,
            criado_em=timezone.now(),
        )
    except IntegrityError:
        # Unique code hit -> duplicate QR / idempotency
        raise PurchaseDuplicateError("Uma compra com este código já foi registada.")

    # Update last activity (same behaviour as templates)
    perfil = target_user.perfil
    perfil.ultima_actividade = timezone.now()
    perfil.save(update_fields=["ultima_actividade"])

    return PurchaseResult(
        movement_id=mov.id,
        pontos_adicionados=pontos,
        valor_compra=compra_val,
        fidelidade_id=fidelidade.id,
        code=code,
    )