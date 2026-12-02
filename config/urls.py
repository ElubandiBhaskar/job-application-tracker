from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("accounts.urls")),
    path("api/", include("tracker.urls")),
    path("", include("web.urls")),
]

handler404 = "web.views.not_found"
