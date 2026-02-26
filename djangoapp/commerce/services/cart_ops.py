# djangoapp/commerce/services/cart_ops.py
from __future__ import annotations

from typing import Any

from django.db import transaction
from django.utils import timezone

from djangoapp.commerce.models import (
    Cart,
    CartItem,
    CartItemComboSelection,
    ComboChoiceGroup,
    ComboChoiceOption,
    Product,
)
from djangoapp.commerce.services.pricing_resolver import resolve_product_price


def apply_combo_selections(item: CartItem, selections: list[dict[str, Any]]) -> None:
    """
    Move a lógica da view para aqui para ficar testável.
    Mantém comportamento igual ao que tens hoje.
    """
    combo = item.product

    groups = (
        ComboChoiceGroup.objects
        .filter(combo=combo)
        .order_by("sort_order", "pk")
    )

    group_by_id = {group.pk: group for group in groups}
    counts: dict[int, int] = {group.pk: 0 for group in groups}

    if groups.exists() and not selections:
        for group in groups:
            if group.min_select > 0:
                raise ValueError("Este menu requer seleções obrigatórias (ex: bebida e acompanhamento).")

    seen_option_ids: set[int] = set()

    for s in selections:
        group_id = int(s["group_id"])
        option_id = int(s["option_id"])
        qty = int(s.get("quantity", 1))

        if qty < 1:
            raise ValueError("Seleção inválida: quantity tem de ser >= 1.")

        if option_id in seen_option_ids:
            raise ValueError("Seleção inválida: opção repetida.")
        seen_option_ids.add(option_id)

        g = group_by_id.get(group_id)
        if g is None:
            raise ValueError("Seleção inválida: grupo não pertence a este combo.")

        try:
            opt = (
                ComboChoiceOption.objects
                .select_related("group", "product", "group__combo")
                .get(pk=option_id)
            )
        except ComboChoiceOption.DoesNotExist:
            raise ValueError("Seleção inválida: opção não encontrada.")

        if opt.group.pk != g.pk:
            raise ValueError("Seleção inválida: opção não pertence ao grupo.")

        if not opt.is_active:
            raise ValueError("Seleção inválida: opção inativa.")

        if opt.product.status != Product.Status.ACTIVE or not opt.product.is_sellable:
            raise ValueError("Seleção inválida: produto da opção indisponível.")

        CartItemComboSelection.objects.create(
            item=item,
            group=g,
            option=opt,
            quantity=qty,
        )
        counts[g.pk] += qty

        if counts[g.pk] > g.max_select:
            raise ValueError(f"Selecionaste demasiado em '{g.name}'.")

    for group in groups:
        c = counts[group.pk]
        if c < group.min_select:
            raise ValueError(f"Falta selecionar em '{group.name}'.")


@transaction.atomic
def cart_add_item(
    *,
    cart: Cart,
    product: Product,
    quantity: int,
    note: str = "",
    selections: list[dict[str, Any]] | None = None,
) -> CartItem:
    """
    Cria um CartItem com snapshot de preço (unit_price) com base no tier do carrinho.
    Para combos, aplica as selections.
    """
    if quantity < 1:
        raise ValueError("quantity tem de ser >= 1.")

    selections = selections or []

    # Resolve unit price (snapshot)
    unit_price = resolve_product_price(product, cart.pricing_tier, at=cart.created_at)

    item = CartItem.objects.create(
        cart=cart,
        product=product,
        quantity=quantity,
        note=note,
        unit_price=unit_price,
        applied_tier=cart.pricing_tier,
        priced_at=timezone.now(),
    )

    if product.product_type == Product.ProductType.COMBO:
        apply_combo_selections(item=item, selections=selections)

    return item