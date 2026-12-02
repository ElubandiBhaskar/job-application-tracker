from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.public("web/login.html")),
    path("register/", views.public("web/register.html")),
    path("", views.protected("web/dashboard.html", "dashboard")),
    path("applications/", views.protected("web/applications.html", "applications")),
    path("applications/new/", views.protected("web/application_form.html", "applications")),
    path("applications/<int:pk>/", views.protected("web/application_detail.html", "applications")),
    path("applications/<int:pk>/edit/", views.protected("web/application_form.html", "applications")),
    path("companies/", views.protected("web/companies.html", "companies")),
    path("account/", views.protected("web/account.html", "account")),
]
