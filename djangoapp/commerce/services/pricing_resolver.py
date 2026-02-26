# djangoapp/commerce/services/pricing_resolver.py
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from django.utils import timezone

from djangoapp.commerce.models.catalog import Product, ProductPrice


def resolve_product_price(
    product: Product,
    tier: str,
    at: datetime | None = None,
    *,
    fallback_to_adult: bool = True,
) -> Decimal:
    """
    Resolve o preço de um produto para um tier numa data.
    - pega no último ProductPrice com valid_from <= at
    - fallback opcional para adult
    - fallback final para product.base_price
    """
    at = at or timezone.now()
    tier = (tier or "").strip() or ProductPrice.Tier.ADULT

    row = (
        ProductPrice.objects
        .filter(product=product, tier=tier, valid_from__lte=at)
        .order_by("-valid_from")
        .first()
    )
    if row:
        return row.price

    if fallback_to_adult and tier != ProductPrice.Tier.ADULT:
        row2 = (
            ProductPrice.objects
            .filter(product=product, tier=ProductPrice.Tier.ADULT, valid_from__lte=at)
            .order_by("-valid_from")
            .first()
        )
        if row2:
            return row2.price

    return product.base_price