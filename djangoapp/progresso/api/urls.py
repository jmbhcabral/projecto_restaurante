# djangoapp/progresso/api/urls.py
from django.urls import path

from djangoapp.progresso.api.views.leaderboard import (
    LeaderboardMeApiView,
    LeaderboardTopApiView,
)
from djangoapp.progresso.api.views.me import ProgressoMeApiView

app_name = "progresso_api"

urlpatterns = [
    path("me/", ProgressoMeApiView.as_view(), name="progresso_me"),
    path("leaderboard/me/", LeaderboardMeApiView.as_view(), name="leaderboard_me"),
    path("leaderboard/top/", LeaderboardTopApiView.as_view(), name="leaderboard_top"),
]