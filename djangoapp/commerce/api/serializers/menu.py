# djangoapp/commerce/api/serializers/menu.py
from __future__ import annotations

from rest_framework import serializers

from djangoapp.commerce.models.catalog import Category, Product
from djangoapp.commerce.models.menu import MenuProfile


class MenuProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuProfile
        fields = ("id", "name", "slug", "is_active", "created_at", "updated_at")


class BulkCategoryRuleSerializer(serializers.Serializer):
    category_id = serializers.IntegerField()
    is_visible = serializers.BooleanField(required=False)
    sort_order = serializers.IntegerField(required=False)


class BulkProductRuleSerializer(serializers.Serializer):
    category_id = serializers.IntegerField()
    product_id = serializers.IntegerField()
    is_visible = serializers.BooleanField(required=False)
    sort_order = serializers.IntegerField(required=False)


class MenuBulkUpsertSerializer(serializers.Serializer):
    categories = BulkCategoryRuleSerializer(many=True, required=False, default=list)
    products = BulkProductRuleSerializer(many=True, required=False, default=list)

    def validate(self, attrs):
        cat_ids = {c["category_id"] for c in attrs.get("categories", [])} | {p["category_id"] for p in attrs.get("products", [])}
        prod_ids = {p["product_id"] for p in attrs.get("products", [])}

        existing_cats = set(Category.objects.filter(id__in=cat_ids).values_list("id", flat=True))
        missing_cats = cat_ids - existing_cats
        if missing_cats:
            raise serializers.ValidationError({"categories": f"Categorias inválidas: {sorted(missing_cats)}"})

        existing_prods = set(Product.objects.filter(id__in=prod_ids).values_list("id", flat=True))
        missing_prods = prod_ids - existing_prods
        if missing_prods:
            raise serializers.ValidationError({"products": f"Produtos inválidos: {sorted(missing_prods)}"})

        # enforce product.category == category_id
        prod_map = {p.id: p for p in Product.objects.select_related("category").filter(id__in=prod_ids)}
        for r in attrs.get("products", []):
            p = prod_map.get(r["product_id"])
            if p and p.category_id and p.category_id != r["category_id"]:
                raise serializers.ValidationError(
                    {"products": f"Produto {p.id} ({p.sku}) não pertence à categoria {r['category_id']}."}
                )

        return attrs