# ./djangoapp/commerce/services/menu_visibility.py
from __future__ import annotations

from typing import Any

from djangoapp.commerce.models.catalog import Category, Product
from djangoapp.commerce.models.menu import (
    MenuCategoryVisibility,
    MenuProductVisibility,
    MenuProfile,
)

DEFAULT_PROFILE_SLUG = "default"
STUDENT_PROFILE_SLUG = "student"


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
    """
    category_rules = list(MenuCategoryVisibility.objects.filter(profile=profile))
    product_rules = list(MenuProductVisibility.objects.filter(profile=profile))

    cat_rule_map = {r.category_id: r for r in category_rules}
    prod_rule_map = {(r.category_id, r.product_id): r for r in product_rules}

    categories = list(Category.objects.select_related("parent").all())
    products = list(
        Product.objects.select_related("category")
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
        visible: list[tuple[int, Product]] = []

        for p in plist:
            pr = prod_rule_map.get((cat.id, p.id))
            if pr and not pr.is_visible:
                continue
            visible.append((pr.sort_order if pr else 0, p))

        visible.sort(key=lambda t: (t[0], t[1].name.lower()))
        return [
            {
                "id": p.id,
                "sku": p.sku,
                "name": p.name,
                "description": p.description,
            }
            for (_, p) in visible
        ]

    payload: list[dict[str, Any]] = []

    # top-level categories = parent_id is None
    parents = sorted(children_by_parent.get(None, []), key=cat_sort_key)

    for parent in parents:
        if not is_cat_visible(parent.id):
            continue

        # products directly in parent
        parent_products = build_products_payload(parent)

        # children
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