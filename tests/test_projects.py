from bson import ObjectId


def test_create_project_sets_owner_and_member(client, user_a):
    headers, user_id = user_a
    resp = client.post("/api/projects", json={"name": "  Pradeep Project  ", "description": "d"}, headers=headers)
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["name"] == "Pradeep Project"
    assert body["owner_id"] == user_id
    assert body["member_ids"] == [user_id]
    assert body["created_at"] and body["updated_at"]


def test_create_project_validation(client, user_a):
    headers, _ = user_a
    for payload in ({}, {"name": "   "}, {"name": 5}, {"name": "ok", "description": 5}):
        assert client.post("/api/projects", json=payload, headers=headers).status_code == 400


def test_list_projects_only_mine_newest_first(client, user_a, user_b):
    a, _ = user_a
    b, _ = user_b
    client.post("/api/projects", json={"name": "first"}, headers=a)
    client.post("/api/projects", json={"name": "second"}, headers=a)
    client.post("/api/projects", json={"name": "Member Project"}, headers=b)
    names_a = [p["name"] for p in client.get("/api/projects", headers=a).get_json()]
    names_b = [p["name"] for p in client.get("/api/projects", headers=b).get_json()]
    assert names_a == ["second", "first"]
    assert names_b == ["Member Project"]


def test_get_project_member_ok_non_member_404(client, user_a, user_b, project):
    a, _ = user_a
    b, _ = user_b
    assert client.get(f"/api/projects/{project['id']}", headers=a).status_code == 200
    assert client.get(f"/api/projects/{project['id']}", headers=b).status_code == 404


def test_get_project_invalid_and_unknown_id(client, user_a):
    a, _ = user_a
    assert client.get("/api/projects/not-an-id", headers=a).status_code == 400
    assert client.get(f"/api/projects/{ObjectId()}", headers=a).status_code == 404


def test_update_project_owner_only(client, user_a, user_b, project):
    a, _ = user_a
    b, _ = user_b
    url = f"/api/projects/{project['id']}"
    denied = client.patch(url, json={"name": "Unauthorized Rename"}, headers=b)
    assert denied.status_code == 404
    ok = client.patch(url, json={"name": "Pradeep Project Updated", "description": "new"}, headers=a)
    assert ok.status_code == 200
    assert ok.get_json()["name"] == "Pradeep Project Updated"
    assert client.get(url, headers=a).get_json()["description"] == "new"


def test_update_project_validation(client, user_a, project):
    a, _ = user_a
    url = f"/api/projects/{project['id']}"
    assert client.patch(url, json={"name": "  "}, headers=a).status_code == 400
    assert client.patch(url, json={}, headers=a).status_code == 400
    assert client.patch(url, json={"unknown": 1}, headers=a).status_code == 400
    assert client.patch(url, json={"description": 7}, headers=a).status_code == 400
    assert client.patch("/api/projects/bad", json={"name": "x"}, headers=a).status_code == 400


def test_delete_project_owner_only_and_removes_tasks(app, client, user_a, user_b, project):
    a, _ = user_a
    b, _ = user_b
    pid = project["id"]
    for i in range(3):
        client.post(f"/api/projects/{pid}/tasks", json={"title": f"t{i}"}, headers=a)
    assert app.db.tasks.count_documents({}) == 3
    assert client.delete(f"/api/projects/{pid}", headers=b).status_code == 404
    assert app.db.projects.count_documents({}) == 1
    assert client.delete(f"/api/projects/{pid}", headers=a).status_code == 200
    assert app.db.projects.count_documents({}) == 0
    assert app.db.tasks.count_documents({}) == 0
    assert client.get(f"/api/projects/{pid}", headers=a).status_code == 404


def test_delete_project_does_not_touch_other_projects_tasks(app, client, user_a, project):
    a, _ = user_a
    other = client.post("/api/projects", json={"name": "other"}, headers=a).get_json()
    client.post(f"/api/projects/{other['id']}/tasks", json={"title": "Keep Task"}, headers=a)
    client.post(f"/api/projects/{project['id']}/tasks", json={"title": "Drop Task"}, headers=a)
    client.delete(f"/api/projects/{project['id']}", headers=a)
    assert app.db.tasks.count_documents({}) == 1
    assert app.db.tasks.find_one()["title"] == "Keep Task"
