# ./djangoapp/commerce/api/serializers/catalog.py
from __future__ import annotations

from rest_framework import serializers

from djangoapp.commerce.api.serializers.catalog_images import (
    CatalogProductImageSerializer,
)
from djangoapp.commerce.models import Category, Product


class CategorySerializer(serializers.ModelSerializer):
    parent_id = serializers.IntegerField(source="parent_id", read_only=True)

    class Meta:
        model = Category
        fields = ("id", "name", "slug", "parent_id")


class ProductListSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    primary_image_url = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "id",
            "sku",
            "name",
            "description",
            "base_price",
            "status",
            "is_sellable",
            "product_type",
            "category",
            "primary_image_url",
        )

    def get_primary_image_url(self, obj: Product):
        # English comment: Requires images prefetched to avoid N+1.
        img = next((i for i in obj.images.all() if i.is_primary), None)
        return img.url if img else None


class ProductDetailSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)

    # English comment: Default ingredients that make up the product (burger composition).
    default_ingredients = serializers.SerializerMethodField()

    # ✅ Opção B: devolve lista completa de imagens
    images = CatalogProductImageSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = (
            "id",
            "sku",
            "name",
            "description",
            "base_price",
            "status",
            "is_sellable",
            "product_type",
            "category",
            "default_ingredients",
            "images",
            "created_at",
            "updated_at",
        )

    def get_default_ingredients(self, obj: Product):
        # English comment: `default_ingredients__ingredient` should be prefetched in the viewset.
        return [
            {"id": di.ingredient_id, "name": di.ingredient.name}
            for di in obj.default_ingredients.all()
        ]