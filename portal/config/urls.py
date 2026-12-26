from django.urls import path

from core.views import health
from statements.views import StatementListCreateView, StatementPdfView

urlpatterns = [
    path("health", health),
    path("internal/statements", StatementListCreateView.as_view()),
    path("internal/statements/<uuid:statement_id>/pdf", StatementPdfView.as_view()),
    # TODO: /internal/insights, /internal/jobs/pool-stats, /verify/<code>, /m/*
]
