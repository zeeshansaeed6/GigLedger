from django.urls import path

from core.views import health
from statements.verify_views import verify_check, verify_detail
from statements.views import StatementListCreateView, StatementPdfView, StatementRevokeView

urlpatterns = [
    path("health", health),
    path("internal/statements", StatementListCreateView.as_view()),
    path("internal/statements/<uuid:statement_id>/pdf", StatementPdfView.as_view()),
    path("internal/statements/<uuid:statement_id>/revoke", StatementRevokeView.as_view()),
    path("verify/<str:code>", verify_detail, name="verify-detail"),
    path("verify/<str:code>/check", verify_check, name="verify-check"),
    # TODO: /internal/insights, /internal/jobs/pool-stats, /m/*
]
