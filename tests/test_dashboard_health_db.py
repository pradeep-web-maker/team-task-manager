import pytest
from pymongo.errors import PyMongoError


def test_dashboard_empty(client, user_a):
    headers, _ = user_a
    body = client.get("/api/dashboard", headers=headers).get_json()
    assert body == {
        "project_count": 0,
        "task_count": 0,
        "tasks_by_status": {"completed": 0, "in_progress": 0, "todo": 0},
    }


def test_dashboard_counts_only_accessible_projects(client, user_a, user_b, project):
    a, _ = user_a
    b, _ = user_b
    pid = project["id"]
    ids = []
    for i in range(4):
        ids.append(client.post(f"/api/projects/{pid}/tasks", json={"title": f"t{i}"}, headers=a).get_json()["id"])
    client.patch(f"/api/tasks/{ids[0]}", json={"status": "in_progress"}, headers=a)
    client.patch(f"/api/tasks/{ids[1]}", json={"status": "completed"}, headers=a)
    client.patch(f"/api/tasks/{ids[2]}", json={"status": "completed"}, headers=a)
    other = client.post("/api/projects", json={"name": "Member Project"}, headers=b).get_json()
    for i in range(5):
        client.post(f"/api/projects/{other['id']}/tasks", json={"title": f"b{i}"}, headers=b)
    dash_a = client.get("/api/dashboard", headers=a).get_json()
    assert dash_a["project_count"] == 1
    assert dash_a["task_count"] == 4
    assert dash_a["tasks_by_status"] == {"completed": 2, "in_progress": 1, "todo": 1}
    dash_b = client.get("/api/dashboard", headers=b).get_json()
    assert dash_b["project_count"] == 1 and dash_b["task_count"] == 5


def test_health_returns_503_when_mongo_ping_fails(app, client):
    class BrokenDb:
        def command(self, *_args, **_kwargs):
            raise PyMongoError("simulated outage")
    app.db = BrokenDb()
    resp = client.get("/health")
    assert resp.status_code == 503
    assert resp.get_json()["database"] == "unavailable"


def test_database_errors_on_api_calls_return_503_without_internals(app, client, user_a):
    headers, _ = user_a

    class BrokenDb:
        def __getattr__(self, _name):
            raise PyMongoError("mongodb://user:secret@host:27017 refused")
    app.db = BrokenDb()
    resp = client.get("/api/projects", headers=headers)
    assert resp.status_code == 503
    assert "secret" not in resp.get_data(as_text=True)


def test_unexpected_exception_returns_generic_500(app, client, user_a, monkeypatch):
    headers, _ = user_a
    app.config["PROPAGATE_EXCEPTIONS"] = False

    def boom(*_a, **_k):
        raise RuntimeError("secret internal detail")
    monkeypatch.setattr("app.routes.projects.object_id_or_400", boom)
    resp = client.get("/api/projects/abc", headers=headers)
    assert resp.status_code == 500
    assert resp.get_json() == {"error": "Internal server error"}


def test_response_has_request_id_header(client):
    assert client.get("/health").headers.get("X-Request-ID")
    assert client.get("/health", headers={"X-Request-ID": "abc-123"}).headers["X-Request-ID"] == "abc-123"


def test_indexes_created(app):
    users = app.db.users.index_information()
    assert any(info.get("unique") and info["key"] == [("email", 1)] for info in users.values())
    task_keys = [info["key"] for info in app.db.tasks.index_information().values()]
    assert [("project_id", 1), ("status", 1)] in task_keys
    assert [("assignee_id", 1), ("due_date", 1)] in task_keys
    project_keys = [info["key"] for info in app.db.projects.index_information().values()]
    assert [("owner_id", 1), ("created_at", -1)] in project_keys


def test_unique_email_index_enforced_at_db_level(app):
    from pymongo.errors import DuplicateKeyError
    app.db.users.insert_one({"email": "duplicate@pradeep.test"})
    with pytest.raises(DuplicateKeyError):
        app.db.users.insert_one({"email": "duplicate@pradeep.test"})
