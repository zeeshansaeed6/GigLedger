from django.test import Client
from rest_framework.test import APIRequestFactory

from core.permissions import HasInternalKey


def test_health():
    assert Client().get("/health").json() == {"status": "ok"}


def test_internal_key_permission():
    f = APIRequestFactory()
    assert not HasInternalKey().has_permission(f.get("/"), None)
    assert HasInternalKey().has_permission(f.get("/", HTTP_X_INTERNAL_KEY="change-me"), None)
