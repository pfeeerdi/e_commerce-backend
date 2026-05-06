"""Shared pytest fixtures.

Loads env vars BEFORE the application is imported so the auth modules pick
up test secrets instead of trying to load real production values.
"""
from __future__ import annotations

import importlib
import os

import pytest


@pytest.fixture(scope="session", autouse=True)
def _set_test_env() -> None:
    os.environ.setdefault("APP_ENV", "test")
    os.environ.setdefault("FLASK_SECRET_KEY", "test-secret-key")
    os.environ.setdefault("SESSION_COOKIE_SECURE", "false")
    os.environ.setdefault("BASIC_AUTH_USERS", "alice:correct-horse,bob:other-secret")
    os.environ.setdefault("PLATFORM_WEBHOOK_SECRET", "platform-shared-secret")
    os.environ.setdefault("SUPPORT_WEBHOOK_SECRET", "support-shared-secret")
    os.environ.setdefault("RETURN_NOTIFICATION_TOKEN", "static-bearer-token")


@pytest.fixture()
def client():
    # Import lazily so the env fixture runs first.
    # Re-import basic_auth to refresh its module-level credential cache.
    import app.auth.basic_auth as basic_auth
    from app import app as flask_app

    importlib.reload(basic_auth)

    flask_app.config["TESTING"] = True
    with flask_app.test_client() as test_client:
        yield test_client
