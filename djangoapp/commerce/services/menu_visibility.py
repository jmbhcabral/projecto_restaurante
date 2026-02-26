# djangoapp/commerce/services/menu_visibility.py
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
    Output:
      [
        { "category": {...}, "products": [...] },
        ...
      ]
    Already ordered by category sort_order and product sort_order.
    """
    category_rules = list(MenuCategoryVisibility.objects.filter(profile=profile))
    product_rules = list(MenuProductVisibility.objects.filter(profile=profile))

    cat_rule_map = {r.category_id: r for r in category_rules}
    prod_rule_map = {(r.category_id, r.product_id): r for r in product_rules}

    categories = list(Category.objects.all())
    products = list(
        Product.objects.select_related("category")
        .filter(status=Product.Status.ACTIVE, is_sellable=True, category__isnull=False)
    )

    # group products by category
    by_cat: dict[int, list[Product]] = {}
    for p in products:
        if not p.category_id:
            continue
        by_cat.setdefault(p.category_id, []).append(p)

    # category ordering: rule.sort_order (default 0) then name
    def cat_key(c: Category):
        r = cat_rule_map.get(c.id)
        return ((r.sort_order if r else 0), c.name.lower())

    payload: list[dict[str, Any]] = []

    for c in sorted(categories, key=cat_key):
        cr = cat_rule_map.get(c.id)
        if cr and not cr.is_visible:
            continue

        plist = by_cat.get(c.id, [])
        visible_products: list[tuple[int, Product]] = []

        for p in plist:
            pr = prod_rule_map.get((c.id, p.id))
            if pr and not pr.is_visible:
                continue
            visible_products.append((pr.sort_order if pr else 0, p))

        visible_products.sort(key=lambda t: (t[0], t[1].name.lower()))

        payload.append(
            {
                "category": {"id": c.id, "name": c.name, "slug": c.slug},
                "products": [
                    {
                        "id": p.id,
                        "sku": p.sku,
                        "name": p.name,
                        "description": p.description,
                    }
                    for (_, p) in visible_products
                ],
            }
        )

    return payload


def get_profile_by_slug(slug: str) -> MenuProfile | None:
    return MenuProfile.objects.filter(slug=slug, is_active=True).first()


def get_default_profile() -> MenuProfile | None:
    return get_profile_by_slug(DEFAULT_PROFILE_SLUG)


def get_student_profile() -> MenuProfile | None:
    return get_profile_by_slug(STUDENT_PROFILE_SLUG)