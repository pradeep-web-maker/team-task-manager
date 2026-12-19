import os
import uuid
import pytest
from app import create_app


def _connect():
    uri = os.getenv("TEST_MONGO_URI", "mongodb://localhost:27017/")
    try:
        from pymongo import MongoClient
        client = MongoClient(uri, serverSelectionTimeoutMS=1000, tz_aware=True)
        client.admin.command("ping")
        return client
    except Exception:
        import mongomock
        return mongomock.MongoClient(tz_aware=True)


@pytest.fixture()
def app():
    client = _connect()
    db_name = f"team_task_manager_test_{uuid.uuid4().hex[:8]}"
    application = create_app({
        "TESTING": True,
        "MONGO_CLIENT": client,
        "MONGO_DB_NAME": db_name,
        "JWT_SECRET_KEY": "test-jwt-secret-key-with-sufficient-length-1234",
        "SECRET_KEY": "test-secret",
    })
    yield application
    client.drop_database(db_name)
    client.close()


@pytest.fixture()
def client(app):
    return app.test_client()


class Auth:
    def __init__(self, client):
        self.client = client

    def register(self, name="Pradeep", email="goggipradeep5@gmail.com", password="Pradeep@000"):
        return self.client.post(
            "/api/auth/register", json={"name": name, "email": email, "password": password}
        )

    def login(self, email="goggipradeep5@gmail.com", password="Pradeep@000"):
        return self.client.post("/api/auth/login", json={"email": email, "password": password})

    def user(self, name="Pradeep", email="goggipradeep5@gmail.com", password="Pradeep@000"):
        reg = self.register(name, email, password)
        assert reg.status_code == 201, reg.get_json()
        token = self.login(email, password).get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}, reg.get_json()["id"]


@pytest.fixture()
def auth(client):
    return Auth(client)


@pytest.fixture()
def user_a(auth):
    return auth.user("Pradeep", "goggipradeep5@gmail.com")


@pytest.fixture()
def user_b(auth):
    return auth.user("Pradeep Member", "pradeep.member@pradeep.test")


@pytest.fixture()
def project(client, user_a):
    headers, _ = user_a
    resp = client.post(
        "/api/projects",
        json={"name": "Pradeep Task Manager Project", "description": "Task management project created by Pradeep"},
        headers=headers,
    )
    assert resp.status_code == 201
    return resp.get_json()
