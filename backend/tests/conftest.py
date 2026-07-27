from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure the isolated test environment before application modules are imported.
_TEST_DIR = Path(tempfile.mkdtemp(prefix="keli-kali-tests-"))
os.environ["ENVIRONMENT"] = "test"
os.environ["DEBUG"] = "false"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DIR / 'test.sqlite3'}"
os.environ["AUTO_CREATE_TABLES"] = "true"
os.environ["AUTO_SEED"] = "true"
os.environ["PAYMENT_PROVIDER"] = "dev"
os.environ["AI_PROVIDER"] = "local"
os.environ["LIVE_PROVIDER"] = "dev"
os.environ["EMAIL_PROVIDER"] = "console"
os.environ["STORAGE_PROVIDER"] = "local"
os.environ["UPLOAD_DIR"] = str(_TEST_DIR / "uploads")
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-with-at-least-forty-eight-characters-1234567890"


@pytest.fixture(scope="session")
def client():
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
