# ./djangoapp/commerce/services/cart_loader.py
from __future__ import annotations

from django.db.models import Prefetch

from djangoapp.commerce.models import Cart, CartItem


def load_cart(cart_id: int) -> Cart:
    """
    - Single source of truth for cart loading
    - Ensures serializer + pricing have all relations loaded efficiently
    """
    items_qs = (
        CartItem.objects
        .select_related("product", "product__category")
        .prefetch_related(
            "product__images",
            "product__default_ingredients__ingredient",  # ✅ useful for UI + validation
            "addons__option__ingredient",
            "addons__option__fiscal_product",            # ✅ new: needed for barcode payload
            "removed_ingredients__ingredient",
            "combo_selections__group",
            "combo_selections__option__product",
        )
    )

    return (
        Cart.objects
        .prefetch_related(
            Prefetch("items", queryset=items_qs),
        )
        .get(pk=cart_id)
    )