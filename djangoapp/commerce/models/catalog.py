# ./djangoapp/commerce/models/catalog.py
from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Category(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)

    # Optional parent category for hierarchical menus (e.g. Burgers -> Kids/Momentos).
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="children",
        db_index=True,
    )

    def __str__(self):
        return self.name


class Product(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    class ProductType(models.TextChoices):
        SINGLE = "single", "Single"
        COMBO = "combo", "Combo"

    sku = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL)

    # Store price as Decimal to avoid floating point precision issues
    base_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    is_sellable = models.BooleanField(default=True)

    product_type = models.CharField(
        max_length=16,
        choices=ProductType.choices,
        default=ProductType.SINGLE,
    )

    # English comment: Barcode used in the fiscal/POS system (EAN/UPC/Code128).
    barcode = models.CharField(
        max_length=32,
        blank=True,
        null=True,
        unique=True,
        db_index=True,
        help_text="Código de barras do artigo no sistema de faturação. Opcional.",
    )

    def __str__(self) -> str:
        return f"{self.name} - {self.sku}"


class ProductComponent(TimeStampedModel):
    """
    Fixed components for combos/packs (BOM).
    parent = combo product
    component = product included by default (fixed)
    """
    parent = models.ForeignKey("Product", on_delete=models.CASCADE, related_name="components")
    component = models.ForeignKey("Product", on_delete=models.PROTECT, related_name="used_in_combos")

    quantity = models.PositiveIntegerField(default=1)
    is_required = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(check=Q(quantity__gte=1), name="combo_component_qty_gte_1"),
            models.UniqueConstraint(fields=["parent", "component"], name="uniq_combo_component"),
        ]

    def __str__(self) -> str:
        return f"{self.parent.sku} includes {self.component.sku} x{self.quantity}"


class Ingredient(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class IngredientPrice(TimeStampedModel):
    """
    Price history for an ingredient.
    We pick the latest price where valid_from <= now (or cart.created_at).
    """
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE, related_name="prices")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    valid_from = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(price__gte=0),
                name="ingredient_price_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["ingredient", "-valid_from"]),
        ]

    def __str__(self) -> str:
        return f"{self.ingredient.name} @ {self.price} (from {self.valid_from})"


class ProductDefaultIngredient(TimeStampedModel):
    """
    Ingredients included by default in the product.
    If the user removes one: price does NOT change, but we store that choice.
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="default_ingredients")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product", "ingredient"],
                name="uniq_default_ingredient_per_product",
            )
        ]

    def __str__(self) -> str:
        return f"{self.product.sku} includes {self.ingredient.name}"


class ProductPrice(TimeStampedModel):
    """
    Price history for a product.
    We pick the latest price where valid_from <= now (or cart.created_at).
    """

    class Tier(models.TextChoices):
        ADULT = "adult", "Adult"
        KIDS = "kids", "Kids"

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="prices",
    )

    tier = models.CharField(
        max_length=16,
        choices=Tier.choices,
        default=Tier.ADULT,
        db_index=True,
    )

    price = models.DecimalField(max_digits=10, decimal_places=2)
    valid_from = models.DateTimeField()

    class Meta:
        indexes = [
            models.Index(fields=["product", "tier", "-valid_from"]),
        ]
        constraints = [
            models.CheckConstraint(
                check=models.Q(price__gte=0),
                name="product_price_non_negative",
            ),
            models.UniqueConstraint(
                fields=["product", "tier", "valid_from"],
                name="uniq_product_price_tier_valid_from",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product.sku} [{self.tier}] @ {self.price} (from {self.valid_from})"


class IngredientUnit(models.TextChoices):
    G = "g", "Grams"
    ML = "ml", "Milliliters"
    UNIT = "unit", "Unit"


class IngredientComponent(TimeStampedModel):
    """
    English comment:
    Recipe/BOM for composite ingredients.
    parent = composite ingredient (e.g. 'House Sauce')
    component = base ingredient (e.g. 'Mayo', 'Mustard')
    """

    parent = models.ForeignKey("Ingredient", on_delete=models.CASCADE, related_name="recipe_components")
    component = models.ForeignKey("Ingredient", on_delete=models.PROTECT, related_name="used_in_recipes")

    quantity = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal("0.000"))
    unit = models.CharField(max_length=8, choices=IngredientUnit.choices, default=IngredientUnit.G)

    class Meta:
        constraints = [
            models.CheckConstraint(check=Q(quantity__gt=0), name="ingredient_component_qty_gt_0"),
            models.UniqueConstraint(fields=["parent", "component"], name="uniq_ingredient_component"),
        ]
        indexes = [
            models.Index(fields=["parent"]),
            models.Index(fields=["component"]),
        ]

    def clean(self):
        super().clean()

        # English comment: Prevent self-reference.
        if self.parent_id and self.component_id and self.parent_id == self.component_id:
            raise ValidationError("Um ingrediente não pode conter-se a si próprio.")

        # English comment: Prevent simple cycles (A -> B when B already depends on A).
        if self.parent_id and self.component_id:
            if self._creates_cycle(parent_id=self.parent_id, component_id=self.component_id):
                raise ValidationError("Ciclo detetado na receita (ingrediente composto).")

    @staticmethod
    def _creates_cycle(*, parent_id: int, component_id: int) -> bool:
        """
        English comment:
        Detect cycles by walking up from `component` through its own recipe components.
        If we reach `parent`, we'd create a cycle.
        """
        seen: set[int] = set()
        stack: list[int] = [component_id]

        while stack:
            cur = stack.pop()
            if cur == parent_id:
                return True
            if cur in seen:
                continue
            seen.add(cur)

            # Import inside to avoid circular import issues.
            children = (
                IngredientComponent.objects
                .filter(parent_id=cur)
                .values_list("component_id", flat=True)
            )
            stack.extend(list(children))

        return False

    def __str__(self) -> str:
        return f"{self.parent.name} <- {self.component.name} ({self.quantity}{self.unit})"