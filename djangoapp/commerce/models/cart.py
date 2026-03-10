# djangoapp/commerce/models/cart.py
from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from django.conf import settings
from django.db import models
from django.db.models import Q

from djangoapp.commerce.models.catalog import Ingredient, Product, TimeStampedModel
from djangoapp.commerce.models.combos import ComboChoiceGroup, ComboChoiceOption
from djangoapp.commerce.models.pricing import AddOnOption

if TYPE_CHECKING:
    pass


class CounterSequence(TimeStampedModel):
    """
    Sequência diária para números de balcão (tipo senha/ticket).
    - 1..N por dia
    """
    day = models.DateField(unique=True, db_index=True)
    last_number = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.day} last={self.last_number}"


class Cart(TimeStampedModel):
    class PricingTier(models.TextChoices):
        ADULT = "adult", "Adult"
        KIDS = "kids", "Kids"

    class ServiceMode(models.TextChoices):
        COUNTER = "counter", "Counter"
        TABLE = "table", "Table"

    class Fulfillment(models.TextChoices):
        EAT_IN = "eat_in", "Eat In"
        TAKEAWAY = "takeaway", "Takeaway"
        # FUTURO: DELIVERY = "delivery", "Delivery"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    session_key = models.CharField(max_length=120, blank=True, default="")
    is_active = models.BooleanField(default=True)

    pricing_tier = models.CharField(
        max_length=16,
        choices=PricingTier.choices,
        default=PricingTier.ADULT,
        db_index=True,
    )

    service_mode = models.CharField(
        max_length=16,
        choices=ServiceMode.choices,
        default=ServiceMode.COUNTER,
        db_index=True,
    )

    fulfillment = models.CharField(
        max_length=16,
        choices=Fulfillment.choices,
        default=Fulfillment.EAT_IN,
        db_index=True,
    )

    # Balcão: número sequencial (ex: 27)
    counter_number = models.PositiveIntegerField(null=True, blank=True, db_index=True)

    # Mesas
    table_number = models.PositiveIntegerField(null=True, blank=True, db_index=True)
    party_size = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "is_active"]),
            models.Index(fields=["session_key", "is_active"]),
            models.Index(fields=["service_mode", "is_active"]),
            models.Index(fields=["table_number", "is_active"]),
        ]
        constraints = [
            models.CheckConstraint(check=Q(counter_number__gte=1) | Q(counter_number__isnull=True), name="cart_counter_number_gte_1_or_null"),
            models.CheckConstraint(check=Q(table_number__gte=1) | Q(table_number__isnull=True), name="cart_table_number_gte_1_or_null"),
            models.CheckConstraint(check=Q(party_size__gte=1) | Q(party_size__isnull=True), name="cart_party_size_gte_1_or_null"),
        ]

    def __str__(self) -> str:
        return f"Cart {self.pk}"


class CartItem(TimeStampedModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)

    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))

    applied_tier = models.CharField(
        max_length=16,
        choices=Cart.PricingTier.choices,
        default=Cart.PricingTier.ADULT,
        db_index=True,
    )

    priced_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=280, blank=True, default="")

    class Meta:
        constraints = [
            models.CheckConstraint(check=Q(quantity__gte=1), name="cart_item_qty_gte_1"),
        ]

    def __str__(self) -> str:
        return f"{self.cart.id} - {self.product.sku} x{self.quantity} [{self.applied_tier}]"


class CartItemAddOn(TimeStampedModel):
    item = models.ForeignKey(CartItem, on_delete=models.CASCADE, related_name="addons")
    option = models.ForeignKey(AddOnOption, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(check=Q(quantity__gte=1), name="cart_addon_qty_gte_1"),
            models.UniqueConstraint(fields=["item", "option"], name="uniq_cart_item_addon"),
        ]

    def __str__(self) -> str:
        return f"{self.item.id} + {self.option.id} x{self.quantity}"


class CartItemRemovedIngredient(TimeStampedModel):
    """
    Removing a default ingredient does NOT change price, but must be recorded.
    """
    item = models.ForeignKey(CartItem, on_delete=models.CASCADE, related_name="removed_ingredients")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["item", "ingredient"], name="uniq_cart_item_removed_ingredient"),
        ]

    def __str__(self) -> str:
        return f"{self.item.id} - {self.ingredient.name}"


class CartItemComboSelection(TimeStampedModel):
    """
    Stores selections for combo items.
    One row per selected option (per cart item).
    """
    item = models.ForeignKey(CartItem, on_delete=models.CASCADE, related_name="combo_selections")
    group = models.ForeignKey(ComboChoiceGroup, on_delete=models.PROTECT)
    option = models.ForeignKey(ComboChoiceOption, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(check=Q(quantity__gte=1), name="cart_combo_sel_qty_gte_1"),
            models.UniqueConstraint(fields=["item", "option"], name="uniq_cart_combo_item_option"),
        ]

    def __str__(self) -> str:
        return f"{self.item.id} / {self.group.name} -> {self.option.product.sku} x{self.quantity}"