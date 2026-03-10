# ./djangoapp/commerce/models/pricing.py
from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from djangoapp.commerce.models.catalog import Ingredient, Product, TimeStampedModel


class AddOnGroup(TimeStampedModel):
    """
    Example: "Extras", "Molhos", "Queijos".
    Can be attached to products.
    """
    name = models.CharField(max_length=120)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="addon_groups")

    # rules
    min_select = models.PositiveIntegerField(default=0)
    max_select = models.PositiveIntegerField(default=10)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(max_select__gte=models.F("min_select")),
                name="addon_group_max_gte_min",
            ),
            models.UniqueConstraint(
                fields=["product", "name"],
                name="uniq_addon_group_name_per_product",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product.sku} / {self.name}"


class AddOnOption(TimeStampedModel):
    """
    An option inside a group. Usually maps to an ingredient (e.g. extra cheese),
    but we store a price snapshot here for stability and control.

    fiscal_product (optional):
      - Allows mapping this add-on to a sellable Product with SKU/barcode in the fiscal system.
      - Needed when the invoicing software requires barcodes for extras.
    """
    group = models.ForeignKey(AddOnGroup, on_delete=models.CASCADE, related_name="options")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT)

    # price delta for selecting this option (>= 0)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))

    is_active = models.BooleanField(default=True)

    # English comment: Optional fiscal Product for barcode/SKU integration.
    fiscal_product = models.ForeignKey(
        Product,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="addon_options",
        help_text="Produto fiscal (SKU/barcode) associado a este extra. Opcional.",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(check=Q(price__gte=0), name="addon_option_price_non_negative"),
            models.UniqueConstraint(
                fields=["group", "ingredient"],
                name="uniq_addon_ingredient_per_group",
            ),
        ]

    def clean(self):
        super().clean()
        if self.fiscal_product and self.fiscal_product.product_type == Product.ProductType.COMBO:
            raise ValidationError("O fiscal_product de um extra não pode ser um combo.")

    def __str__(self) -> str:
        return f"{self.group} -> {self.ingredient.name} (+{self.price})"