import os
import tempfile

# 앱을 불러오기 전에 테스트 전용 DB와 데모 모드를 고정한다.
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["NTS_SERVICE_KEY"] = ""
os.environ["AI_MODE"] = "rules"
os.environ["TOSS_CLIENT_KEY"] = os.environ["TOSS_SECRET_KEY"] = os.environ["ADMIN_PASSWORD"] = ""

import pytest
from fastapi.testclient import TestClient

from app.db import Base, engine
from app.main import app


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def login(client):
    def _login(username):
        res = client.post("/api/login", json={"username": username, "password": "demo1234!"})
        assert res.status_code == 200, res.text
        return {"Authorization": f"Bearer {res.json()['token']}"}
    return _login
