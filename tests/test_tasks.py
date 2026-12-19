from bson import ObjectId


def tasks_url(project):
    return f"/api/projects/{project['id']}/tasks"


def make_task(client, headers, project, **fields):
    payload = {"title": "A task", **fields}
    resp = client.post(tasks_url(project), json=payload, headers=headers)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def test_create_task_defaults(client, user_a, project):
    headers, user_id = user_a
    task = make_task(client, headers, project, title="  Pradeep Task  ")
    assert task["title"] == "Pradeep Task"
    assert task["status"] == "todo"
    assert task["priority"] == "medium"
    assert task["assignee_id"] == user_id
    assert task["created_by"] == user_id
    assert task["project_id"] == project["id"]
    assert task["due_date"] is None


def test_create_task_full_payload_and_due_date_normalised_to_utc(client, user_a, project):
    headers, _ = user_a
    task = make_task(
        client, headers, project,
        title="Pradeep Auth Task", description="Task details by Pradeep", priority="high",
        due_date="2026-12-20T18:00:00+05:30",
    )
    assert task["priority"] == "high"
    assert task["description"] == "Task details by Pradeep"
    assert task["due_date"].startswith("2026-12-20T12:30:00")


def test_create_task_accepts_z_suffix_and_date_only(client, user_a, project):
    headers, _ = user_a
    assert make_task(client, headers, project, due_date="2026-12-20T10:00:00Z")["due_date"]
    assert make_task(client, headers, project, due_date="2026-12-20")["due_date"]


def test_create_task_invalid_values_return_400(client, user_a, project):
    headers, _ = user_a
    bad_payloads = [
        {},
        {"title": "   "},
        {"title": 5},
        {"title": "x", "priority": "urgent"},
        {"title": "x", "status": "done"},
        {"title": "x", "due_date": "next friday"},
        {"title": "x", "due_date": 12345},
        {"title": "x", "assignee_id": "nope"},
        {"title": "x", "assignee_id": str(ObjectId())},
    ]
    for payload in bad_payloads:
        resp = client.post(tasks_url(project), json=payload, headers=headers)
        assert resp.status_code == 400, payload
        assert "error" in resp.get_json()


def test_create_task_with_existing_assignee(client, user_a, user_b, project):
    a, _ = user_a
    _, b_id = user_b
    task = make_task(client, a, project, assignee_id=b_id)
    assert task["assignee_id"] == b_id


def test_create_task_invalid_project_id_400_unknown_404(client, user_a):
    headers, _ = user_a
    assert client.post("/api/projects/bad/tasks", json={"title": "x"}, headers=headers).status_code == 400
    resp = client.post(f"/api/projects/{ObjectId()}/tasks", json={"title": "x"}, headers=headers)
    assert resp.status_code == 404


def test_non_member_cannot_create_or_list_tasks(client, user_a, user_b, project):
    a, _ = user_a
    b, _ = user_b
    make_task(client, a, project)
    assert client.post(tasks_url(project), json={"title": "x"}, headers=b).status_code == 404
    assert client.get(tasks_url(project), headers=b).status_code == 404


def test_list_filters_and_pagination(client, user_a, project):
    headers, _ = user_a
    for i in range(7):
        make_task(client, headers, project, title=f"low-{i}", priority="low")
    for i in range(3):
        make_task(client, headers, project, title=f"high-{i}", priority="high")
    done = make_task(client, headers, project, title="done-one", priority="high")
    client.patch(f"/api/tasks/{done['id']}", json={"status": "completed"}, headers=headers)
    url = tasks_url(project)
    body = client.get(url, headers=headers).get_json()
    assert body["pagination"] == {"page": 1, "limit": 10, "total": 11, "pages": 2}
    assert len(body["items"]) == 10
    page2 = client.get(url + "?page=2", headers=headers).get_json()
    assert len(page2["items"]) == 1
    limited = client.get(url + "?limit=4&page=3", headers=headers).get_json()
    assert limited["pagination"] == {"page": 3, "limit": 4, "total": 11, "pages": 3}
    assert len(limited["items"]) == 3
    low = client.get(url + "?priority=low&limit=100", headers=headers).get_json()
    assert low["pagination"]["total"] == 7
    assert all(t["priority"] == "low" for t in low["items"])
    completed = client.get(url + "?status=completed", headers=headers).get_json()
    assert [t["title"] for t in completed["items"]] == ["done-one"]
    combo = client.get(url + "?status=todo&priority=high", headers=headers).get_json()
    assert combo["pagination"]["total"] == 3


def test_list_is_newest_first_and_no_overlap_between_pages(client, user_a, project):
    headers, _ = user_a
    for i in range(5):
        make_task(client, headers, project, title=f"t{i}")
    url = tasks_url(project)
    p1 = client.get(url + "?limit=2&page=1", headers=headers).get_json()["items"]
    p2 = client.get(url + "?limit=2&page=2", headers=headers).get_json()["items"]
    assert [t["title"] for t in p1] == ["t4", "t3"]
    assert {t["id"] for t in p1}.isdisjoint({t["id"] for t in p2})


def test_list_clamps_limit_and_page(client, user_a, project):
    headers, _ = user_a
    make_task(client, headers, project)
    url = tasks_url(project)
    assert client.get(url + "?limit=1000", headers=headers).get_json()["pagination"]["limit"] == 100
    assert client.get(url + "?limit=0", headers=headers).get_json()["pagination"]["limit"] == 1
    assert client.get(url + "?page=-5", headers=headers).get_json()["pagination"]["page"] == 1
    assert client.get(url + "?limit=abc", headers=headers).get_json()["pagination"]["limit"] == 10


def test_list_invalid_filters_return_400(client, user_a, project):
    headers, _ = user_a
    url = tasks_url(project)
    assert client.get(url + "?status=bogus", headers=headers).status_code == 400
    assert client.get(url + "?priority=bogus", headers=headers).status_code == 400


def test_list_empty_project(client, user_a, project):
    headers, _ = user_a
    body = client.get(tasks_url(project), headers=headers).get_json()
    assert body["items"] == []
    assert body["pagination"]["total"] == 0 and body["pagination"]["pages"] == 0


def test_update_task_workflow(client, user_a, project):
    headers, _ = user_a
    task = make_task(client, headers, project)
    url = f"/api/tasks/{task['id']}"
    r = client.patch(url, json={"status": "in_progress"}, headers=headers)
    assert r.status_code == 200 and r.get_json()["status"] == "in_progress"
    r = client.patch(url, json={"status": "completed", "priority": "low"}, headers=headers)
    assert r.get_json()["status"] == "completed" and r.get_json()["priority"] == "low"
    r = client.patch(url, json={"status": "todo"}, headers=headers)
    assert r.get_json()["status"] == "todo"


def test_update_task_fields(client, user_a, user_b, project):
    a, _ = user_a
    _, b_id = user_b
    task = make_task(client, a, project, due_date="2026-12-20T10:00:00Z")
    url = f"/api/tasks/{task['id']}"
    r = client.patch(
        url,
        json={"title": "  New title ", "description": "d", "assignee_id": b_id,
              "due_date": "2027-01-01T00:00:00Z"},
        headers=a,
    )
    body = r.get_json()
    assert r.status_code == 200
    assert body["title"] == "New title" and body["description"] == "d"
    assert body["assignee_id"] == b_id
    assert body["due_date"].startswith("2027-01-01")
    assert body["updated_at"] >= task["updated_at"]
    cleared = client.patch(url, json={"due_date": None}, headers=a).get_json()
    assert cleared["due_date"] is None


def test_update_task_validation(client, user_a, project):
    headers, _ = user_a
    task = make_task(client, headers, project)
    url = f"/api/tasks/{task['id']}"
    bad = [
        {}, {"unknown": 1}, {"title": " "}, {"status": "done"}, {"priority": "urgent"},
        {"assignee_id": "bad"}, {"assignee_id": str(ObjectId())}, {"assignee_id": None},
        {"due_date": "garbage"},
    ]
    for payload in bad:
        assert client.patch(url, json=payload, headers=headers).status_code == 400, payload
    assert client.patch("/api/tasks/not-an-id", json={"status": "todo"}, headers=headers).status_code == 400


def test_update_and_delete_task_denied_for_non_member_or_missing(client, user_a, user_b, project):
    a, _ = user_a
    b, _ = user_b
    task = make_task(client, a, project)
    url = f"/api/tasks/{task['id']}"
    assert client.patch(url, json={"status": "completed"}, headers=b).status_code == 404
    assert client.delete(url, headers=b).status_code == 404
    unknown = f"/api/tasks/{ObjectId()}"
    assert client.patch(unknown, json={"status": "completed"}, headers=a).status_code == 404
    assert client.delete(unknown, headers=a).status_code == 404
    assert client.get(tasks_url(project), headers=a).get_json()["items"][0]["status"] == "todo"


def test_delete_task(client, user_a, project):
    headers, _ = user_a
    task = make_task(client, headers, project)
    assert client.delete(f"/api/tasks/{task['id']}", headers=headers).status_code == 200
    assert client.get(tasks_url(project), headers=headers).get_json()["items"] == []
    assert client.delete(f"/api/tasks/{task['id']}", headers=headers).status_code == 404
