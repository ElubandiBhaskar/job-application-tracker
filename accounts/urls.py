from django.urls import path

from . import api

urlpatterns = [
    path("auth/register/", api.register),
    path("auth/login/", api.login_view),
    path("auth/logout/", api.logout_view),
    path("auth/me/", api.me),
    path("auth/change-password/", api.change_password),
]
