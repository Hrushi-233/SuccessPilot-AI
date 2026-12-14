import os
import tempfile
from pathlib import Path

# Always isolate tests before importing the application.
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update(
    DATA_DIR=tmp.name,
    DATABASE_URL="sqlite:///" + (Path(tmp.name) / "test.db").as_posix(),
    JWT_SECRET="test-only-secret-generated-for-fixtures-1234",
    REFERENCE_DATE="2026-04-01",
    AI_MODE="mock",
    EMAIL_MODE="simulated",
)
import pytest
from fastapi.testclient import TestClient
from backend.app.db import Base, Session, engine
from backend.app.main import app
from scripts.create_user import create
from scripts.seed_database import seed


@pytest.fixture(scope="session")
def client():
    Base.metadata.create_all(engine)
    with Session.begin() as db:
        seed(db)
        seed(db)
    for name, role in [
        ("reviewer", "manager"),
        ("reader", "viewer"),
        ("other", "manager"),
    ]:
        create(name, role, "passphrase-for-tests")
    return TestClient(app)


@pytest.fixture
def headers(client):
    def login(name="reviewer"):
        response = client.post(
            "/api/login", json={"name": name, "password": "passphrase-for-tests"}
        )
        return {"Authorization": "Bearer " + response.json()["token"]}

    return login


@pytest.fixture(autouse=True)
def reset_request_limits():
    from backend.app.main import windows

    windows.clear()
