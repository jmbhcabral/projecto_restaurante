# ./djangoapp/commerce/api/views/cart.py
from __future__ import annotations

from typing import Any, Mapping, cast

from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from djangoapp.commerce.api.permissions import IsCartOwner
from djangoapp.commerce.api.serializers.cart import (
    CartAddAddonInputSerializer,
    CartAddItemInputSerializer,
    CartRemoveAddonInputSerializer,
    CartRemoveDefaultIngredientInputSerializer,
    CartSerializer,
    CartStartInputSerializer,
    CartUpdateContextInputSerializer,
    CartUpdateItemInputSerializer,
)
from djangoapp.commerce.models import (
    AddOnOption,
    Cart,
    CartItem,
    CartItemAddOn,
    CartItemRemovedIngredient,
    Product,
    ProductDefaultIngredient,
)
from djangoapp.commerce.models.cart import CounterSequence
from djangoapp.commerce.services.cart_loader import load_cart
from djangoapp.commerce.services.cart_ops import cart_add_item
from djangoapp.commerce.services.pricing_resolver import resolve_product_price


def _ensure_session_key(request) -> str:
    session_key = request.session.session_key or ""
    if not session_key:
        request.session.save()
        session_key = request.session.session_key or ""
    return session_key


def get_or_create_active_cart(request) -> Cart:
    user = request.user if request.user.is_authenticated else None
    session_key = _ensure_session_key(request)

    cart, _ = Cart.objects.get_or_create(
        is_active=True,
        user=user,
        session_key="" if user else session_key,
        defaults={"session_key": "" if user else session_key},
    )
    return cart


class CartViewSet(viewsets.ViewSet):
    permission_classes = [IsCartOwner]

    @action(detail=False, methods=["post"], url_path="start")
    @transaction.atomic
    def start(self, request):
        inp = CartStartInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = cast(Mapping[str, Any], inp.validated_data)

        user = request.user if request.user.is_authenticated else None
        session_key = _ensure_session_key(request)

        Cart.objects.filter(
            is_active=True,
            user=user,
            session_key="" if user else session_key,
        ).update(is_active=False, updated_at=timezone.now())

        pricing_tier = str(data["pricing_tier"])
        service_mode = str(data.get("service_mode", Cart.ServiceMode.COUNTER))
        fulfillment = str(data.get("fulfillment", Cart.Fulfillment.EAT_IN))
        table_number = data.get("table_number")
        party_size = data.get("party_size")

        counter_number = None
        if service_mode == Cart.ServiceMode.COUNTER:
            today = timezone.localdate()
            seq, _ = CounterSequence.objects.select_for_update().get_or_create(day=today)
            seq.last_number += 1
            seq.save(update_fields=["last_number", "updated_at"])
            counter_number = seq.last_number

        cart = Cart.objects.create(
            user=user,
            session_key="" if user else session_key,
            is_active=True,
            pricing_tier=pricing_tier,
            service_mode=service_mode,
            fulfillment=fulfillment,
            counter_number=counter_number,
            table_number=table_number if service_mode == Cart.ServiceMode.TABLE else None,
            party_size=party_size if service_mode == Cart.ServiceMode.TABLE else None,
        )

        self.check_object_permissions(request, cart)

        cart = load_cart(cart.pk)
        return Response(CartSerializer(cart).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="me")
    def me(self, request):
        cart = get_or_create_active_cart(request)
        self.check_object_permissions(request, cart)

        cart = load_cart(cart.pk)
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    def retrieve(self, request, pk=None):
        cart = get_or_create_active_cart(request)
        self.check_object_permissions(request, cart)

        cart = load_cart(cart.pk)
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="items")
    @transaction.atomic
    def add_item(self, request):
        cart = get_or_create_active_cart(request)
        self.check_object_permissions(request, cart)

        inp = CartAddItemInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = cast(Mapping[str, Any], inp.validated_data)

        product_id = int(data["product_id"])
        qty = int(data["quantity"])
        note = str(data.get("note", ""))

        product = Product.objects.get(pk=product_id)

        try:
            cart_add_item(
                cart=cart,
                product=product,
                quantity=qty,
                note=note,
                selections=list(cast(list[dict[str, Any]], data.get("selections", []))),
            )
        except ValueError as e:
            raise ValidationError({"detail": str(e)})

        cart = load_cart(cart.pk)
        return Response(CartSerializer(cart).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["patch"], url_path=r"items/(?P<item_id>\d+)")
    @transaction.atomic
    def update_item(self, request, item_id=None):
        cart = get_or_create_active_cart(request)
        self.check_object_permissions(request, cart)

        try:
            item = CartItem.objects.select_related("cart").get(pk=item_id, cart=cart)
        except CartItem.DoesNotExist:
            return Response({"detail": "Item não encontrado."}, status=status.HTTP_404_NOT_FOUND)

        inp = CartUpdateItemInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = cast(Mapping[str, Any], inp.validated_data)

        for k, v in data.items():
            setattr(item, k, v)

        update_fields = list(data.keys()) + ["updated_at"]
        item.save(update_fields=update_fields)

        cart = load_cart(cart.pk)
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["delete"], url_path=r"items/(?P<item_id>\d+)")
    @transaction.atomic
    def remove_item(self, request, item_id=None):
        cart = get_or_create_active_cart(request)
        self.check_object_permissions(request, cart)

        deleted, _ = CartItem.objects.filter(pk=item_id, cart=cart).delete()
        if deleted == 0:
            return Response({"detail": "Item não encontrado."}, status=status.HTTP_404_NOT_FOUND)

        cart = load_cart(cart.pk)
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path=r"items/(?P<item_id>\d+)/addons")
    @transaction.atomic
    def add_addon(self, request, item_id=None):
        cart = get_or_create_active_cart(request)
        self.check_object_permissions(request, cart)

        try:
            item = CartItem.objects.select_related("product").get(pk=item_id, cart=cart)
        except CartItem.DoesNotExist:
            return Response({"detail": "Item não encontrado."}, status=status.HTTP_404_NOT_FOUND)

        inp = CartAddAddonInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = cast(Mapping[str, Any], inp.validated_data)

        option = AddOnOption.objects.select_related("group", "group__product", "fiscal_product").get(pk=int(data["option_id"]))

        if option.group.product_id != item.product_id:
            return Response({"detail": "Extra não pertence a este produto."}, status=status.HTTP_400_BAD_REQUEST)

        addon, created = CartItemAddOn.objects.get_or_create(
            item=item,
            option=option,
            defaults={"quantity": int(data["quantity"])},
        )
        if not created:
            addon.quantity += int(data["quantity"])
            addon.save(update_fields=["quantity", "updated_at"])

        cart = load_cart(cart.pk)
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["delete"], url_path=r"items/(?P<item_id>\d+)/addons")
    @transaction.atomic
    def remove_addon(self, request, item_id=None):
        cart = get_or_create_active_cart(request)
        self.check_object_permissions(request, cart)

        try:
            item = CartItem.objects.get(pk=item_id, cart=cart)
        except CartItem.DoesNotExist:
            return Response({"detail": "Item não encontrado."}, status=status.HTTP_404_NOT_FOUND)

        inp = CartRemoveAddonInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = cast(Mapping[str, Any], inp.validated_data)

        deleted, _ = CartItemAddOn.objects.filter(item=item, option_id=int(data["option_id"])).delete()
        if deleted == 0:
            return Response({"detail": "Extra não encontrado."}, status=status.HTTP_404_NOT_FOUND)

        cart = load_cart(cart.pk)
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path=r"items/(?P<item_id>\d+)/remove-ingredient")
    @transaction.atomic
    def remove_default_ingredient(self, request, item_id=None):
        cart = get_or_create_active_cart(request)
        self.check_object_permissions(request, cart)

        try:
            item = CartItem.objects.select_related("product").get(pk=item_id, cart=cart)
        except CartItem.DoesNotExist:
            return Response({"detail": "Item não encontrado."}, status=status.HTTP_404_NOT_FOUND)

        inp = CartRemoveDefaultIngredientInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = cast(Mapping[str, Any], inp.validated_data)
        ingredient_id = int(data["ingredient_id"])

        is_default = ProductDefaultIngredient.objects.filter(
            product_id=item.product_id,
            ingredient_id=ingredient_id,
        ).exists()
        if not is_default:
            return Response(
                {"detail": "Só podes remover ingredientes base deste produto."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        CartItemRemovedIngredient.objects.get_or_create(item=item, ingredient_id=ingredient_id)

        cart = load_cart(cart.pk)
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["patch"], url_path="context")
    @transaction.atomic
    def update_context(self, request):
        cart = get_or_create_active_cart(request)
        self.check_object_permissions(request, cart)

        inp = CartUpdateContextInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = cast(Mapping[str, Any], inp.validated_data)

        new_tier = data.get("pricing_tier", cart.pricing_tier)
        new_service_mode = data.get("service_mode", cart.service_mode)
        new_fulfillment = data.get("fulfillment", cart.fulfillment)
        reprice_items = bool(data.get("reprice_items", False))

        has_items = cart.items.exists()
        tier_changed = new_tier != cart.pricing_tier
        service_mode_changed = new_service_mode != cart.service_mode

        if has_items and tier_changed:
            reprice_items = True

        if has_items and service_mode_changed and not reprice_items:
            raise ValidationError(
                {
                    "detail": (
                        "Carrinho já tem itens. "
                        "Para mudar service_mode, envia reprice_items=true "
                        "(ou cria um carrinho novo)."
                    )
                }
            )

        cart.pricing_tier = new_tier
        cart.service_mode = new_service_mode
        cart.fulfillment = new_fulfillment

        if new_service_mode == Cart.ServiceMode.TABLE:
            cart.table_number = data.get("table_number", cart.table_number)
            cart.party_size = data.get("party_size", cart.party_size)
            cart.counter_number = None

        elif new_service_mode == Cart.ServiceMode.COUNTER:
            cart.table_number = None
            cart.party_size = None
            if cart.counter_number is None:
                today = timezone.localdate()
                seq, _ = CounterSequence.objects.select_for_update().get_or_create(day=today)
                seq.last_number += 1
                seq.save(update_fields=["last_number", "updated_at"])
                cart.counter_number = seq.last_number

        cart.save(
            update_fields=[
                "pricing_tier",
                "service_mode",
                "fulfillment",
                "counter_number",
                "table_number",
                "party_size",
                "updated_at",
            ]
        )

        if has_items and reprice_items:
            now = timezone.now()
            for item in cart.items.select_for_update().select_related("product").all():
                item.unit_price = resolve_product_price(item.product, new_tier, at=cart.created_at)
                item.applied_tier = new_tier
                item.priced_at = now
                item.save(update_fields=["unit_price", "applied_tier", "priced_at", "updated_at"])

        cart = load_cart(cart.pk)
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    # ✅ NEW: payload ready for frontend ESC/POS printing / fiscal entry
    @action(detail=False, methods=["get"], url_path="print-payload")
    def print_payload(self, request):
        cart = get_or_create_active_cart(request)
        self.check_object_permissions(request, cart)
        cart = load_cart(cart.pk)

        warnings: list[dict[str, Any]] = []
        lines: list[dict[str, Any]] = []

        for item in cart.items.all():
            p = item.product
            if not p.barcode:
                warnings.append({"code": "MISSING_PRODUCT_BARCODE", "sku": p.sku, "name": p.name, "cart_item_id": item.id})

            removed = [ri.ingredient.name for ri in item.removed_ingredients.all()]

            addons_payload: list[dict[str, Any]] = []
            for a in item.addons.all():
                fp = getattr(a.option, "fiscal_product", None)
                if not fp:
                    warnings.append({
                        "code": "MISSING_ADDON_FISCAL_PRODUCT",
                        "ingredient": a.option.ingredient.name,
                        "cart_item_id": item.id,
                        "addon_id": a.id,
                    })
                elif not fp.barcode:
                    warnings.append({
                        "code": "MISSING_ADDON_BARCODE",
                        "sku": fp.sku,
                        "name": fp.name,
                        "cart_item_id": item.id,
                        "addon_id": a.id,
                    })

                addons_payload.append({
                    "ingredient_name": a.option.ingredient.name,
                    "label": fp.name if fp else a.option.ingredient.name,
                    "sku": fp.sku if fp else "",
                    "barcode": fp.barcode if fp else "",
                    "qty": int(a.quantity),
                    "unit_price": str(a.option.price),
                })

            lines.append({
                "cart_item_id": item.id,
                "label": p.name,
                "sku": p.sku,
                "barcode": p.barcode or "",
                "qty": int(item.quantity),
                "unit_price": str(item.unit_price),
                "removed_ingredients": removed,
                "addons": addons_payload,
            })

        # Flat fiscal lines: 1 main line + extras lines
        fiscal_lines: list[dict[str, Any]] = []
        for line in lines:
            fiscal_lines.append({
                "kind": "product",
                "label": line["label"],
                "sku": line["sku"],
                "barcode": line["barcode"],
                "qty": line["qty"],
                "unit_price": line["unit_price"],
            })
            for a in line["addons"]:
                fiscal_lines.append({
                    "kind": "addon",
                    "label": a["label"],
                    "sku": a["sku"],
                    "barcode": a["barcode"],
                    "qty": a["qty"],
                    "unit_price": a["unit_price"],
                })

        return Response({
            "ok": True,
            "barcode_format": "CODE128",
            "cart": {
                "id": cart.id,
                "created_at": cart.created_at.isoformat(),
                "pricing_tier": cart.pricing_tier,
                "service_mode": cart.service_mode,
                "fulfillment": cart.fulfillment,
                "counter_number": cart.counter_number,
                "table_number": cart.table_number,
            },
            "lines": lines,
            "fiscal_lines": fiscal_lines,
            "warnings": warnings,
        }, status=status.HTTP_200_OK)