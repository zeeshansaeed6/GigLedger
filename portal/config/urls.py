from django.urls import path

from core.views import health

urlpatterns = [
    path("health", health),
    # TODO: /internal/*, /verify/<code>, /m/insights, /m/statements
]
