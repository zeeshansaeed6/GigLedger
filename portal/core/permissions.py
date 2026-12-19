import secrets

from django.conf import settings
from rest_framework.permissions import BasePermission


class HasInternalKey(BasePermission):
    """core-api and GitHub Actions call /internal/* with X-Internal-Key."""

    def has_permission(self, request, view):
        sent = request.headers.get("X-Internal-Key", "")
        return secrets.compare_digest(sent.encode(), settings.INTERNAL_KEY.encode())
