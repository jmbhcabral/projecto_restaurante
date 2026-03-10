# djangoapp/commerce/api/views/menu.py
from __future__ import annotations

from typing import Any, Mapping, cast

from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from djangoapp.commerce.api.permissions import IsAccessRestricted
from djangoapp.commerce.api.serializers.menu import (
    MenuBulkUpsertSerializer,
    MenuProfileSerializer,
)
from djangoapp.commerce.models.menu import (
    MenuCategoryVisibility,
    MenuProductVisibility,
    MenuProfile,
)
from djangoapp.commerce.services.menu_visibility import (
    DEFAULT_PROFILE_SLUG,
    STUDENT_PROFILE_SLUG,
    get_menu_for_profile,
    get_profile_by_slug,
)
from djangoapp.fidelidade.services.entitlement_flags import (
    has_active_student_entitlement,
)


class MenuPublicViewSet(viewsets.ViewSet):
    """
    Public menu:
      GET /api/commerce/menu/  -> ALWAYS default (anon/public site)
    Private menu:
      GET /api/commerce/menu/me/ -> student if entitlement STUDENT active, else default
    """

    def list(self, request):
        profile = get_profile_by_slug(DEFAULT_PROFILE_SLUG)
        if not profile:
            return Response({"profile": None, "categories": []}, status=status.HTTP_200_OK)

        return Response(
            {
                "profile": {"id": profile.id, "slug": profile.slug, "name": profile.name},
                "categories": get_menu_for_profile(profile),
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="me")
    def me(self, request):
        if request.user.is_authenticated and has_active_student_entitlement(request.user):
            slug = STUDENT_PROFILE_SLUG
        else:
            slug = DEFAULT_PROFILE_SLUG

        profile = get_profile_by_slug(slug)
        if not profile:
            return Response({"profile": None, "categories": []}, status=status.HTTP_200_OK)

        return Response(
            {
                "profile": {"id": profile.id, "slug": profile.slug, "name": profile.name},
                "categories": get_menu_for_profile(profile),
            },
            status=status.HTTP_200_OK,
        )


class MenuProfileAdminViewSet(viewsets.ModelViewSet):
    """
    Admin management:
    - CRUD profiles
    - bulk upsert visibility/order rules (categories + products)
    """
    permission_classes = [IsAccessRestricted]
    queryset = MenuProfile.objects.all().order_by("slug")
    serializer_class = MenuProfileSerializer

    @action(detail=True, methods=["post"], url_path="bulk-upsert")
    @transaction.atomic
    def bulk_upsert(self, request, pk=None):
        profile: MenuProfile = self.get_object()

        inp = MenuBulkUpsertSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = cast(Mapping[str, Any], inp.validated_data)

        # Categories rules
        for r in data.get("categories", []):
            obj, created = MenuCategoryVisibility.objects.get_or_create(
                profile=profile,
                category_id=int(r["category_id"]),
                defaults={
                    "is_visible": bool(r.get("is_visible", True)),
                    "sort_order": int(r.get("sort_order", 0)),
                },
            )
            if not created:
                updated = False
                if "is_visible" in r and obj.is_visible != bool(r["is_visible"]):
                    obj.is_visible = bool(r["is_visible"])
                    updated = True
                if "sort_order" in r and obj.sort_order != int(r["sort_order"]):
                    obj.sort_order = int(r["sort_order"])
                    updated = True
                if updated:
                    obj.save(update_fields=["is_visible", "sort_order", "updated_at"])

        # Products rules
        for r in data.get("products", []):
            obj, created = MenuProductVisibility.objects.get_or_create(
                profile=profile,
                category_id=int(r["category_id"]),
                product_id=int(r["product_id"]),
                defaults={
                    "is_visible": bool(r.get("is_visible", True)),
                    "sort_order": int(r.get("sort_order", 0)),
                },
            )
            if not created:
                updated = False
                if "is_visible" in r and obj.is_visible != bool(r["is_visible"]):
                    obj.is_visible = bool(r["is_visible"])
                    updated = True
                if "sort_order" in r and obj.sort_order != int(r["sort_order"]):
                    obj.sort_order = int(r["sort_order"])
                    updated = True
                if updated:
                    obj.save(update_fields=["is_visible", "sort_order", "updated_at"])

        return Response({"ok": True}, status=status.HTTP_200_OK)