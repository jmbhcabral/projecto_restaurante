# djangoapp/fidelidade/api/serializers/staff_loyalty_plans.py
from __future__ import annotations

from rest_framework import serializers


class StaffLoyaltyPlanItemSerializer(serializers.Serializer):
    code = serializers.CharField()
    title = serializers.CharField()
    kind = serializers.CharField()
    priority = serializers.IntegerField()


class StaffLoyaltyPlansResponseSerializer(serializers.Serializer):
    items = StaffLoyaltyPlanItemSerializer(many=True)