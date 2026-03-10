""" Este módulo contém os serviços para o perfil do utilizador. """
# djangoapp/perfil/services/perfil_service.py
from __future__ import annotations

from dataclasses import dataclass

from django.db import connection, transaction
from django.utils import timezone

from djangoapp.fidelidade.services.defaults import get_default_fidelidade
from djangoapp.perfil.models import Morada, Perfil

SEQ_NAME = "perfil_numero_cliente_seq"


@dataclass(frozen=True)
class CustomerNumberResult:
    numero_cliente: str
    seq_value: int


def allocate_customer_number() -> CustomerNumberResult:
    """
    Allocate customer number using a Postgres sequence (concurrency-safe).
    """
    with connection.cursor() as cursor:
        cursor.execute("SELECT nextval(%s)", [SEQ_NAME])
        seq_value = int(cursor.fetchone()[0])

    return CustomerNumberResult(numero_cliente=f"CEW-{seq_value}", seq_value=seq_value)


@transaction.atomic
def ensure_perfil_business_defaults(perfil: Perfil) -> Perfil:
    """
    Garante invariantes do negócio que DEVEM existir no Perfil.

    Invariantes:
    - numero_cliente existe
    - tipo_fidelidade:
        - se estudante existe -> deriva da resposta
        - senão -> mantém o que tem; se vazio -> DEFAULT
    - has_valid_nif acompanha presença de nif (validação real pode ser noutro lado)
    """
    update_fields: list[str] = []

    # 1) Número de cliente
    if not perfil.numero_cliente:
        res = allocate_customer_number()
        perfil.numero_cliente = res.numero_cliente
        update_fields.append("numero_cliente")

    # 2) Tipo fidelidade
    if perfil.estudante_id:
        expected_tipo = perfil.estudante.tipo_fidelidade
        # English comment: Only write if we actually have a derived type and it's different.
        if expected_tipo and perfil.tipo_fidelidade_id != expected_tipo.id:
            perfil.tipo_fidelidade = expected_tipo
            update_fields.append("tipo_fidelidade")
    else:
        # English comment: DO NOT wipe existing tipo_fidelidade when estudante is None.
        # Only set DEFAULT when missing.
        if perfil.tipo_fidelidade_id is None:
            perfil.tipo_fidelidade = get_default_fidelidade()
            update_fields.append("tipo_fidelidade")

    # 3) Flags derivadas
    has_nif = bool((perfil.nif or "").strip())
    if perfil.has_valid_nif != has_nif:
        perfil.has_valid_nif = has_nif
        update_fields.append("has_valid_nif")

    # 4) Persistência mínima
    if update_fields:
        perfil.updated_at = timezone.now()
        update_fields.append("updated_at")
        perfil.save(update_fields=update_fields)

    return perfil


@transaction.atomic
def refresh_address_capabilities(perfil: Perfil) -> None:
    """
    Mantém flags has_delivery_address / has_billing_address coerentes com a DB.
    """
    user_id = perfil.usuario_id

    has_delivery = Morada.objects.filter(usuario_id=user_id, purpose=Morada.Purpose.DELIVERY, is_active=True).exists()
    has_billing = Morada.objects.filter(usuario_id=user_id, purpose=Morada.Purpose.BILLING, is_active=True).exists()

    changed = False
    if perfil.has_delivery_address != has_delivery:
        perfil.has_delivery_address = has_delivery
        changed = True
    if perfil.has_billing_address != has_billing:
        perfil.has_billing_address = has_billing
        changed = True

    if changed:
        perfil.save(update_fields=["has_delivery_address", "has_billing_address"])