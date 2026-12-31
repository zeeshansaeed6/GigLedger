from django.urls import path

from core.views import health
from insights.views import InsightsListView, PoolStatsJobView
from statements.verify_views import verify_check, verify_detail
from statements.views import StatementListCreateView, StatementPdfView, StatementRevokeView
from webview.auth import enter as webview_enter
from webview.views import (
    insights_page,
    statement_pdf_download,
    statement_revoke,
    statements_page,
)

urlpatterns = [
    path("health", health),
    path("internal/statements", StatementListCreateView.as_view()),
    path("internal/statements/<uuid:statement_id>/pdf", StatementPdfView.as_view()),
    path("internal/statements/<uuid:statement_id>/revoke", StatementRevokeView.as_view()),
    path("internal/jobs/pool-stats", PoolStatsJobView.as_view()),
    path("internal/insights", InsightsListView.as_view()),
    path("verify/<str:code>", verify_detail, name="verify-detail"),
    path("verify/<str:code>/check", verify_check, name="verify-check"),
    path("m/enter", webview_enter, name="webview-enter"),
    path("m/statements", statements_page, name="webview-statements"),
    path(
        "m/statements/<uuid:statement_id>/pdf",
        statement_pdf_download,
        name="webview-statement-pdf",
    ),
    path(
        "m/statements/<uuid:statement_id>/revoke",
        statement_revoke,
        name="webview-statement-revoke",
    ),
    path("m/insights", insights_page, name="webview-insights"),
]
