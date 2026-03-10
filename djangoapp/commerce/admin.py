# ./djangoapp/commerce/admin.py
from __future__ import annotations

from django.contrib import admin, messages

from djangoapp.commerce.models import (
    AddOnGroup,
    AddOnOption,
    Cart,
    CartItem,
    CartItemAddOn,
    CartItemRemovedIngredient,
    Category,
    Ingredient,
    IngredientComponent,
    IngredientPrice,
    MenuCategoryVisibility,
    MenuProductVisibility,
    MenuProfile,
    Order,
    OrderItem,
    OrderItemAddOn,
    OrderItemRemovedIngredient,
    Product,
    ProductDefaultIngredient,
)
from djangoapp.commerce.models.cart import CartItemComboSelection
from djangoapp.commerce.models.combos import ComboChoiceGroup, ComboChoiceOption
from djangoapp.commerce.models.order import OrderItemComboSelection
from djangoapp.commerce.models.product_image import ProductImage
from djangoapp.utils.revalidate import revalidate_public_menu


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    # English comment: If Category.parent exists, show it for hierarchy clarity.
    list_display = ("name", "slug", "parent", "created_at")
    search_fields = ("name", "slug")
    list_filter = ("parent",)
    autocomplete_fields = ("parent",)


class ProductDefaultIngredientInline(admin.TabularInline):
    model = ProductDefaultIngredient
    extra = 1
    autocomplete_fields = ("ingredient",)


class AddOnOptionInline(admin.TabularInline):
    model = AddOnOption
    extra = 1
    autocomplete_fields = ("ingredient", "fiscal_product")


class AddOnGroupInline(admin.TabularInline):
    model = AddOnGroup
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "base_price", "status", "is_sellable")
    search_fields = ("sku", "name")
    list_filter = ("status", "is_sellable", "category")
    autocomplete_fields = ("category",)
    inlines = [ProductDefaultIngredientInline, AddOnGroupInline]


@admin.register(AddOnGroup)
class AddOnGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "product", "min_select", "max_select")
    search_fields = ("name", "product__sku", "product__name")
    autocomplete_fields = ("product",)
    inlines = [AddOnOptionInline]


class IngredientComponentInline(admin.TabularInline):
    # English comment: Recipe/BOM editor for composite ingredients.
    model = IngredientComponent
    fk_name = "parent"
    extra = 0
    autocomplete_fields = ("component",)
    fields = ("component", "quantity", "unit", "created_at", "updated_at")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active")
    search_fields = ("name",)
    list_filter = ("is_active",)
    inlines = [IngredientComponentInline]


@admin.register(IngredientPrice)
class IngredientPriceAdmin(admin.ModelAdmin):
    list_display = ("ingredient", "price", "valid_from", "created_at")
    list_filter = ("ingredient",)
    ordering = ("ingredient", "-valid_from")
    autocomplete_fields = ("ingredient",)


def publicar_menu(modeladmin, request, queryset):
    revalidate_public_menu()
    modeladmin.message_user(
        request,
        "Menu público publicado — cache Next.js invalidado com sucesso.",
        messages.SUCCESS,
    )

publicar_menu.short_description = "📢 Publicar menu público (invalidar cache Next.js)"


@admin.register(MenuProfile)
class MenuProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active")
    search_fields = ("name", "slug")
    list_filter = ("is_active",)
    actions = [publicar_menu]


@admin.register(MenuCategoryVisibility)
class MenuCategoryVisibilityAdmin(admin.ModelAdmin):
    list_display = ("profile", "category", "is_visible", "sort_order")
    search_fields = ("profile__name", "category__name")
    list_filter = ("profile", "category", "is_visible")
    autocomplete_fields = ("profile", "category")

@admin.register(MenuProductVisibility)
class MenuProductVisibilityAdmin(admin.ModelAdmin):
    list_display = ("profile", "category", "product", "is_visible", "sort_order")
    search_fields = ("profile__name", "category__name", "product__name")
    list_filter = ("profile", "category", "product", "is_visible")
    autocomplete_fields = ("profile", "category", "product")


@admin.register(ComboChoiceGroup)
class ComboChoiceGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "combo", "min_select", "max_select")
    search_fields = ("name", "combo__sku", "combo__name")
    autocomplete_fields = ("combo",)


@admin.register(ComboChoiceOption)
class ComboChoiceOptionAdmin(admin.ModelAdmin):
    list_display = ("group", "product", "price_delta", "is_active")
    search_fields = ("group__name", "product__sku", "product__name")
    list_filter = ("group", "product", "is_active")
    autocomplete_fields = ("group", "product")

@admin.register(CartItemComboSelection)
class CartItemComboSelectionAdmin(admin.ModelAdmin):
    list_display = ("item", "group", "option", "quantity")
    search_fields = ("item__id", "group__name", "option__product__sku", "option__product__name")
    list_filter = ("group", "option")
    autocomplete_fields = ("group", "option")


@admin.register(OrderItemComboSelection)
class OrderItemComboSelectionAdmin(admin.ModelAdmin):
    list_display = ("item", "group_name", "product_sku", "product_name", "quantity")
    search_fields = ("item__id", "group_name", "product_sku", "product_name")
    list_filter = ("group_name",)


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ("product", "gcs_path", "public_url", "is_primary", "order")
    search_fields = ("product__sku", "product__name", "gcs_path", "public_url")
    list_filter = ("product", "is_primary", "order")
    autocomplete_fields = ("product",)

# Carts / Orders (optional in admin; keep read-only in real ops)
admin.site.register(Cart)
admin.site.register(CartItem)
admin.site.register(CartItemAddOn)
admin.site.register(CartItemRemovedIngredient)

admin.site.register(Order)
admin.site.register(OrderItem)
admin.site.register(OrderItemAddOn)
admin.site.register(OrderItemRemovedIngredient)