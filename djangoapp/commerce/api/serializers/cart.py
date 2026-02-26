# djangoapp/commerce/api/serializers/cart.py
from __future__ import annotations

from rest_framework import serializers

from djangoapp.commerce.models import (
    AddOnOption,
    Cart,
    CartItem,
    CartItemAddOn,
    CartItemComboSelection,
    CartItemRemovedIngredient,
    Ingredient,
    Product,
)
from djangoapp.commerce.services.pricing import calc_cart_item_total, calc_cart_totals

# ---------------------------
# Start Cart (POS onboarding)
# ---------------------------

class CartStartInputSerializer(serializers.Serializer):
    pricing_tier = serializers.ChoiceField(choices=Cart.PricingTier.choices)

    service_mode = serializers.ChoiceField(
        choices=Cart.ServiceMode.choices,
        default=Cart.ServiceMode.COUNTER,
    )

    fulfillment = serializers.ChoiceField(
        choices=Cart.Fulfillment.choices,
        default=Cart.Fulfillment.EAT_IN,
    )

    # Only for tables
    table_number = serializers.IntegerField(min_value=1, required=False)
    party_size = serializers.IntegerField(min_value=1, required=False)

    def validate(self, attrs):
        service_mode = attrs.get("service_mode")
        table_number = attrs.get("table_number")
        party_size = attrs.get("party_size")

        if service_mode == Cart.ServiceMode.TABLE:
            if not table_number:
                raise serializers.ValidationError({"table_number": "Obrigatório para mesas."})
            if not party_size:
                raise serializers.ValidationError({"party_size": "Obrigatório para mesas."})
        else:
            if table_number is not None:
                raise serializers.ValidationError({"table_number": "Não aplicável no balcão."})
            if party_size is not None:
                raise serializers.ValidationError({"party_size": "Não aplicável no balcão."})

        return attrs

class CartUpdateContextInputSerializer(serializers.Serializer):
    """
    PATCH /api/commerce/cart/context/

    Allows updating the cart "context":
    - pricing_tier (adult/kids)
    - service_mode (counter/table)
    - fulfillment (eat_in/takeaway)
    - table fields when service_mode=table

    Safety:
    - If cart has items, changing tier/service_mode is blocked by default.
    - You can force repricing existing items with reprice_items=true.
    """
    pricing_tier = serializers.ChoiceField(choices=Cart.PricingTier.choices, required=False)
    service_mode = serializers.ChoiceField(choices=Cart.ServiceMode.choices, required=False)
    fulfillment = serializers.ChoiceField(choices=Cart.Fulfillment.choices, required=False)

    table_number = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    party_size = serializers.IntegerField(min_value=1, required=False, allow_null=True)

    reprice_items = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        # We validate consistency ONLY if service_mode is being set/changed.
        service_mode = attrs.get("service_mode")
        table_number_present = "table_number" in attrs
        party_size_present = "party_size" in attrs

        if service_mode is None and (table_number_present or party_size_present):
            raise serializers.ValidationError(
                {"service_mode": "Para definir table_number/party_size tens de enviar service_mode=table."}
            )

        if service_mode == Cart.ServiceMode.TABLE:
            # Must provide both if switching to TABLE
            if not table_number_present or attrs.get("table_number") in (None, 0):
                raise serializers.ValidationError({"table_number": "Obrigatório quando service_mode=table."})
            if not party_size_present or attrs.get("party_size") in (None, 0):
                raise serializers.ValidationError({"party_size": "Obrigatório quando service_mode=table."})

        if service_mode == Cart.ServiceMode.COUNTER:
            # If switching to COUNTER, table fields should not be supplied
            if table_number_present and attrs.get("table_number") is not None:
                raise serializers.ValidationError({"table_number": "Não aplicável quando service_mode=counter."})
            if party_size_present and attrs.get("party_size") is not None:
                raise serializers.ValidationError({"party_size": "Não aplicável quando service_mode=counter."})

        return attrs
# ---------------------------
# Read serializers
# ---------------------------

class CartItemAddOnSerializer(serializers.ModelSerializer):
    option_id = serializers.IntegerField(source="option.pk", read_only=True)
    name = serializers.CharField(source="option.ingredient.name", read_only=True)
    unit_price = serializers.DecimalField(source="option.price", max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = CartItemAddOn
        fields = ("id", "option_id", "name", "unit_price", "quantity")


class CartItemRemovedIngredientSerializer(serializers.ModelSerializer):
    ingredient_id = serializers.IntegerField(source="ingredient.pk", read_only=True)
    name = serializers.CharField(source="ingredient.name", read_only=True)

    class Meta:
        model = CartItemRemovedIngredient
        fields = ("id", "ingredient_id", "name")


class CartItemComboSelectionSerializer(serializers.ModelSerializer):
    group_id = serializers.IntegerField(source="group.pk", read_only=True)
    group_name = serializers.CharField(source="group.name", read_only=True)

    option_id = serializers.IntegerField(source="option.pk", read_only=True)
    option_product_id = serializers.IntegerField(source="option.product.pk", read_only=True)
    option_product_sku = serializers.CharField(source="option.product.sku", read_only=True)
    option_product_name = serializers.CharField(source="option.product.name", read_only=True)

    price_delta = serializers.DecimalField(source="option.price_delta", max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = CartItemComboSelection
        fields = (
            "id",
            "group_id",
            "group_name",
            "option_id",
            "option_product_id",
            "option_product_sku",
            "option_product_name",
            "price_delta",
            "quantity",
        )


class CartItemSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_type = serializers.CharField(source="product.product_type", read_only=True)

    addons = CartItemAddOnSerializer(many=True, read_only=True)
    removed_ingredients = CartItemRemovedIngredientSerializer(many=True, read_only=True)
    combo_selections = CartItemComboSelectionSerializer(many=True, read_only=True)

    # snapshot fields (useful in UI/debug)
    base_unit_price = serializers.DecimalField(source="unit_price", max_digits=10, decimal_places=2, read_only=True)
    applied_tier = serializers.CharField(source="applied_tier", read_only=True)
    priced_at = serializers.DateTimeField(read_only=True)

    # totals
    unit_price = serializers.SerializerMethodField()   # unit FINAL (base + addons + deltas)
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = (
            "id",
            "product",
            "product_sku",
            "product_name",
            "product_type",
            "quantity",
            "note",
            "addons",
            "removed_ingredients",
            "combo_selections",
            "base_unit_price",
            "applied_tier",
            "priced_at",
            "unit_price",
            "line_total",
            "created_at",
        )

    def get_unit_price(self, obj: CartItem) -> str:
        lt = calc_cart_item_total(obj)
        return str(lt.unit)

    def get_line_total(self, obj: CartItem) -> str:
        lt = calc_cart_item_total(obj)
        return str(lt.total)


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = (
            "id",
            "is_active",
            "created_at",
            "pricing_tier",
            "service_mode",
            "fulfillment",
            "counter_number",
            "table_number",
            "party_size",
            "items",
            "subtotal",
        )

    def get_subtotal(self, obj: Cart) -> str:
        return str(calc_cart_totals(obj))


# ---------------------------
# Write serializers (commands)
# ---------------------------

class ComboSelectionInputSerializer(serializers.Serializer):
    group_id = serializers.IntegerField()
    option_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, default=1)


class CartAddItemInputSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, default=1)
    note = serializers.CharField(required=False, allow_blank=True, default="")

    selections = ComboSelectionInputSerializer(many=True, required=False, default=list)

    def validate_product_id(self, value: int) -> int:
        try:
            self._product = Product.objects.get(pk=value)
        except Product.DoesNotExist:
            raise serializers.ValidationError("Produto inválido.")
        if not self._product.is_sellable or self._product.status != "active":
            raise serializers.ValidationError("Produto indisponível.")
        return value

    def validate(self, attrs):
        p = getattr(self, "_product", None)
        if p is None:
            try:
                p = Product.objects.get(pk=attrs.get("product_id"))
            except Product.DoesNotExist:
                raise serializers.ValidationError({"product_id": "Produto inválido."})


class CartUpdateItemInputSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, required=False)
    note = serializers.CharField(required=False, allow_blank=True)


class CartAddAddonInputSerializer(serializers.Serializer):
    option_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, default=1)

    def validate_option_id(self, value: int) -> int:
        if not AddOnOption.objects.filter(pk=value, is_active=True).exists():
            raise serializers.ValidationError("Extra inválido.")
        return value


class CartRemoveAddonInputSerializer(serializers.Serializer):
    option_id = serializers.IntegerField()


class CartRemoveDefaultIngredientInputSerializer(serializers.Serializer):
    ingredient_id = serializers.IntegerField()

    def validate_ingredient_id(self, value: int) -> int:
        if not Ingredient.objects.filter(pk=value, is_active=True).exists():
            raise serializers.ValidationError("Ingrediente inválido.")
        return value