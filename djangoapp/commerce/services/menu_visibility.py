# ./djangoapp/commerce/services/menu_visibility.py
from __future__ import annotations

import re
from typing import Any

from django.db.models import Prefetch

from djangoapp.commerce.models.catalog import Category, Product
from djangoapp.commerce.models.menu import (
    MenuCategoryVisibility,
    MenuProductVisibility,
    MenuProfile,
)
from djangoapp.commerce.models.product_image import ProductImage

DEFAULT_PROFILE_SLUG = "default"
STUDENT_PROFILE_SLUG = "student"

# English comment: Strip trailing "(...)" to get the "base" display name.
_TRAILING_PARENS_RE = re.compile(r"\s*\([^)]*\)\s*$")


def _base_product_name(name: str) -> str:
    # English comment: Example: "Cheese (Sandwich)" -> "Cheese"
    return _TRAILING_PARENS_RE.sub("", (name or "").strip()).strip()


def _primary_image_url(p: Product) -> str | None:
    """
    English comment: Assumes `images` is prefetched to avoid N+1 queries.
    """
    img = next((i for i in p.images.all() if i.is_primary), None)
    return img.url if img else None


def get_menu_for_profile(profile: MenuProfile) -> list[dict[str, Any]]:
    """
    Output (hierarchical):
      [
        {
          "category": {...parent...},
          "products": [...],                 # products directly in parent category
          "subcategories": [
            { "category": {...child...}, "products": [...] },
            ...
          ]
        },
        ...
      ]
    Ordering:
    - CategoryVisibility.sort_order (default 0), then name
    - ProductVisibility.sort_order (default 0), then name

    NOTE:
    - Products are grouped by "base name" so variants like:
      "Cheese (Sandwich)" and "Cheese (Menu kids)" appear together.
    """
    category_rules = list(MenuCategoryVisibility.objects.filter(profile=profile))
    product_rules = list(MenuProductVisibility.objects.filter(profile=profile))

    cat_rule_map = {r.category_id: r for r in category_rules}
    prod_rule_map = {(r.category_id, r.product_id): r for r in product_rules}

    categories = list(Category.objects.select_related("parent").all())

    # English comment: Prefetch only the fields we need for menu image rendering.
    images_qs = ProductImage.objects.only(
        "id",
        "product_id",
        "gcs_path",
        "public_url",
        "is_primary",
        "order",
    ).order_by("order", "created_at")

    products = list(
        Product.objects.select_related("category")
        .prefetch_related(Prefetch("images", queryset=images_qs))
        .filter(status=Product.Status.ACTIVE, is_sellable=True, category__isnull=False)
    )

    # group products by category_id
    products_by_cat: dict[int, list[Product]] = {}
    for p in products:
        if not p.category_id:
            continue
        products_by_cat.setdefault(p.category_id, []).append(p)

    # group categories by parent_id
    children_by_parent: dict[int | None, list[Category]] = {}
    for c in categories:
        children_by_parent.setdefault(c.parent_id, []).append(c)

    def cat_sort_key(c: Category):
        r = cat_rule_map.get(c.id)
        return ((r.sort_order if r else 0), c.name.lower())

    def is_cat_visible(cat_id: int) -> bool:
        r = cat_rule_map.get(cat_id)
        return True if r is None else bool(r.is_visible)

    def build_products_payload(cat: Category) -> list[dict[str, Any]]:
        plist = products_by_cat.get(cat.id, [])

        # 1) collect visible variants with their sort order
        visible_variants: list[tuple[int, Product]] = []
        for p in plist:
            pr = prod_rule_map.get((cat.id, p.id))
            if pr and not pr.is_visible:
                continue
            visible_variants.append((pr.sort_order if pr else 0, p))

        # 2) group by base name
        grouped: dict[str, dict[str, Any]] = {}
        for sort_order, p in visible_variants:
            base = _base_product_name(p.name)
            key = base.lower()

            g = grouped.get(key)
            if not g:
                grouped[key] = {
                    "_group_sort": sort_order,  # English comment: base ordering uses best (min) sort order among variants
                    "id": None,                 # optional: can be removed if you don't need group id
                    "name": base,               # group display name
                    "variants": [],
                }
                g = grouped[key]
            else:
                # English comment: Keep min sort_order to order the group.
                if sort_order < g["_group_sort"]:
                    g["_group_sort"] = sort_order

            g["variants"].append(
                {
                    "id": p.id,
                    "sku": p.sku,
                    "name": p.name,  # keep original variant name
                    "description": p.description,
                    "product_type": p.product_type,
                    # ✅ Menu image
                    "primary_image_url": _primary_image_url(p),
                    "base_price": p.base_price,
                }
            )

        # 3) sort variants inside each group, then sort groups
        groups_list = list(grouped.values())
        for g in groups_list:
            g["variants"].sort(key=lambda v: v["name"].lower())

        groups_list.sort(key=lambda g: (g["_group_sort"], g["name"].lower()))

        # 4) remove internal field
        return [{"name": g["name"], "variants": g["variants"]} for g in groups_list]

    payload: list[dict[str, Any]] = []

    # top-level categories = parent_id is None
    parents = sorted(children_by_parent.get(None, []), key=cat_sort_key)

    for parent in parents:
        if not is_cat_visible(parent.id):
            continue

        parent_products = build_products_payload(parent)

        subcats_raw = sorted(children_by_parent.get(parent.id, []), key=cat_sort_key)
        subcats: list[dict[str, Any]] = []
        for child in subcats_raw:
            if not is_cat_visible(child.id):
                continue
            subcats.append(
                {
                    "category": {"id": child.id, "name": child.name, "slug": child.slug},
                    "products": build_products_payload(child),
                }
            )

        payload.append(
            {
                "category": {"id": parent.id, "name": parent.name, "slug": parent.slug},
                "products": parent_products,
                "subcategories": subcats,
            }
        )

    return payload


def get_profile_by_slug(slug: str) -> MenuProfile | None:
    return MenuProfile.objects.filter(slug=slug, is_active=True).first()