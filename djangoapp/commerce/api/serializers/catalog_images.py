# ./djangoapp/commerce/api/serializers/catalog_images.py
from __future__ import annotations

from rest_framework import serializers

from djangoapp.commerce.models.product_image import ProductImage


class CatalogProductImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ("id", "url", "is_primary", "order")
        read_only_fields = fields

    def get_url(self, obj: ProductImage) -> str | None:
        # Uses derived URL (CDN/GCS base) when available.
        return obj.url