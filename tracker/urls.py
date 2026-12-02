from django.urls import path

from . import api

urlpatterns = [
    path("applications/", api.applications),
    path("applications/<int:pk>/", api.application_detail),
    path("applications/<int:pk>/history/", api.application_history),
    path("companies/", api.companies),
    path("companies/<int:pk>/", api.company_detail),
    path("interviews/", api.interviews),
    path("interviews/<int:pk>/", api.interview_detail),
    path("stats/", api.stats),
]
