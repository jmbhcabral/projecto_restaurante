# djangoapp/commerce/models/menu.py
from __future__ import annotations

from django.db import models
from django.db.models import Q
from django.utils.text import slugify

from djangoapp.commerce.models.catalog import Category, Product, TimeStampedModel


class MenuProfile(TimeStampedModel):
    """
    Menu profiles:
    - default
    - student

    Use slug as stable identifier.
    """
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    is_active = models.BooleanField(default=True, db_index=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.slug} ({'active' if self.is_active else 'inactive'})"


class MenuCategoryVisibility(TimeStampedModel):
    """
    Visibility & order of categories for a profile.
    Missing rule => default visible=True, sort_order=0.
    """
    profile = models.ForeignKey(MenuProfile, on_delete=models.CASCADE, related_name="category_rules")
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="+")
    is_visible = models.BooleanField(default=True, db_index=True)
    sort_order = models.IntegerField(default=0, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["profile", "category"], name="uniq_menu_profile_category"),
        ]
        indexes = [
            models.Index(fields=["profile", "is_visible", "sort_order"]),
        ]

    def __str__(self) -> str:
        return f"{self.profile.slug} -> {self.category.slug} visible={self.is_visible} order={self.sort_order}"


class MenuProductVisibility(TimeStampedModel):
    """
    Visibility & order of products *inside a category* for a profile.
    Missing rule => default visible=True, sort_order=0.
    """
    profile = models.ForeignKey(MenuProfile, on_delete=models.CASCADE, related_name="product_rules")
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="+")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="+")
    is_visible = models.BooleanField(default=True, db_index=True)
    sort_order = models.IntegerField(default=0, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["profile", "category", "product"], name="uniq_menu_profile_category_product"),
            models.CheckConstraint(check=Q(sort_order__gte=-10_000) & Q(sort_order__lte=10_000), name="menu_sort_order_range"),
        ]
        indexes = [
            models.Index(fields=["profile", "category", "is_visible", "sort_order"]),
        ]

    def clean(self):
        # Soft validation (admin/forms). Bulk endpoint validates too.
        if self.product.category_id and self.product.category_id != self.category_id:
            raise ValueError("MenuProductVisibility.category must match product.category.")

    def __str__(self) -> str:
        return f"{self.profile.slug}/{self.category.slug}: {self.product.sku} visible={self.is_visible} order={self.sort_order}"