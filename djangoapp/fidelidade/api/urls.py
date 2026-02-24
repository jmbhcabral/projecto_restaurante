# djangoapp/fidelidade/api/urls.py
from django.urls import path

from djangoapp.fidelidade.api.views.me import (
    FidelidadeMeStatsApiView,
    FidelidadeMeSummaryApiView,
)
from djangoapp.fidelidade.api.views.movements import FidelidadeMeMovementsApiView
from djangoapp.fidelidade.api.views.staff_entitlement import (
    FidelidadeStaffAssignEntitlementApiView,
)
from djangoapp.fidelidade.api.views.staff_loyalty_plans import (
    FidelidadeStaffLoyaltyPlansApiView,
)
from djangoapp.fidelidade.api.views.staff_movements import (
    FidelidadeStaffMovementsApiView,
)
from djangoapp.fidelidade.api.views.staff_purchase import FidelidadeStaffPurchaseApiView
from djangoapp.fidelidade.api.views.staff_redeem import FidelidadeStaffRedeemApiView
from djangoapp.fidelidade.api.views.staff_user_lookup import (
    FidelidadeStaffUserLookupApiView,
)

app_name = "fidelidade_api"

urlpatterns = [
    # client-facing API
    path("me/summary/", FidelidadeMeSummaryApiView.as_view(), name="me_summary"),
    path("me/movements/", FidelidadeMeMovementsApiView.as_view(), name="me_movements"),
    path("me/stats/", FidelidadeMeStatsApiView.as_view(), name="me_movements"),


    # admin-facing API
    path("staff/user-lookup/", FidelidadeStaffUserLookupApiView.as_view(), name="staff_user_lookup"),
    path("staff/redeem/", FidelidadeStaffRedeemApiView.as_view(), name="staff_redeem"),
    path("staff/purchase/", FidelidadeStaffPurchaseApiView.as_view(), name="staff_purchase"),
    path("staff/movements/", FidelidadeStaffMovementsApiView.as_view(), name="staff_movements"),
    path("staff/entitlement/assign/", FidelidadeStaffAssignEntitlementApiView.as_view(), name="staff_entitlement_assign"),
    path("staff/loyalty-plans/", FidelidadeStaffLoyaltyPlansApiView.as_view(), name="staff_loyalty_plans"),
]
