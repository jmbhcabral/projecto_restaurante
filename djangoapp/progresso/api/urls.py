# djangoapp/progresso/api/urls.py
from django.urls import path

from djangoapp.progresso.api.views.me import ProgressoMeApiView

app_name = "progresso_api"

urlpatterns = [
    path("me/", ProgressoMeApiView.as_view(), name="progresso_me"),
]