# ./djangoapp/commerce/api/serializers/product_images.py
from __future__ import annotations

from rest_framework import serializers

from djangoapp.commerce.models.product_image import ProductImage


class ProductImageSerializer(serializers.ModelSerializer):
    # English comment: Provide a stable URL for the frontend, derived from settings when possible.
    url = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ("id", "gcs_path", "public_url", "url", "is_primary", "order", "created_at")
        read_only_fields = ("id", "gcs_path", "public_url", "url", "created_at")

    def get_url(self, obj: ProductImage) -> str | None:
        return obj.url