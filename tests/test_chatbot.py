def ask(client, headers, message, **extra):
    return client.post("/api/chatbot/ask", json={"message": message, **extra}, headers=headers)


def add_task(client, headers, project, title, **fields):
    resp = client.post(f"/api/projects/{project['id']}/tasks", json={"title": title, **fields}, headers=headers)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def test_chatbot_requires_token(client):
    resp = client.post("/api/chatbot/ask", json={"message": "help"})
    assert resp.status_code == 401


def test_chatbot_requires_message(client, user_a):
    headers, _ = user_a
    assert client.post("/api/chatbot/ask", json={}, headers=headers).status_code == 400
    assert client.post("/api/chatbot/ask", json={"message": "   "}, headers=headers).status_code == 400
    assert client.post("/api/chatbot/ask", json={"message": 123}, headers=headers).status_code == 400
    assert client.post("/api/chatbot/ask", json={"message": "x" * 501}, headers=headers).status_code == 400


def test_chatbot_help(client, user_a):
    headers, _ = user_a
    body = ask(client, headers, "help").get_json()
    assert body["intent"] == "help"
    assert "overdue" in body["answer"].lower()


def test_chatbot_unknown_question(client, user_a):
    headers, _ = user_a
    body = ask(client, headers, "banana pancake recipe").get_json()
    assert body["intent"] == "unknown"
    assert "did not understand" in body["answer"]


def test_chatbot_team_activity(client, user_a, user_b, project):
    headers, _ = user_a
    _, member_id = user_b
    add_task(client, headers, project, "Design login page", status="in_progress", assignee_id=member_id)
    add_task(client, headers, project, "Write report", status="todo")
    add_task(client, headers, project, "Set up database", status="completed")
    resp = ask(client, headers, "What are my team members doing?")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["intent"] == "team_activity"
    assert "Pradeep Member" in body["answer"]
    assert "Design login page" in body["answer"]
    names = [row["name"] for row in body["data"]]
    assert names == ["Pradeep", "Pradeep Member"]
    owner_row = next(row for row in body["data"] if row["name"] == "Pradeep")
    assert owner_row["todo"] == 1 and owner_row["completed"] == 1


def test_chatbot_team_activity_without_tasks(client, user_a, project):
    headers, _ = user_a
    body = ask(client, headers, "who is working on what").get_json()
    assert body["intent"] == "team_activity"
    assert "no tasks" in body["answer"].lower()


def test_chatbot_person_activity(client, user_a, user_b, project):
    headers, _ = user_a
    _, member_id = user_b
    add_task(client, headers, project, "Member task one", status="in_progress", assignee_id=member_id)
    add_task(client, headers, project, "Owner task", status="todo")
    body = ask(client, headers, "What is Pradeep Member working on?").get_json()
    assert body["intent"] == "person_activity"
    assert "Member task one" in body["answer"]
    assert "Owner task" not in body["answer"]
    assert len(body["data"]) == 1


def test_chatbot_my_tasks(client, user_a, user_b, project):
    headers, _ = user_a
    _, member_id = user_b
    add_task(client, headers, project, "Owner only task")
    add_task(client, headers, project, "Member only task", assignee_id=member_id)
    body = ask(client, headers, "What are my tasks?").get_json()
    assert body["intent"] == "person_activity"
    assert "Owner only task" in body["answer"]
    assert "Member only task" not in body["answer"]


def test_chatbot_overdue(client, user_a, project):
    headers, _ = user_a
    add_task(client, headers, project, "Late task", due_date="2020-01-01T00:00:00Z")
    add_task(client, headers, project, "Late but done", due_date="2020-01-01T00:00:00Z", status="completed")
    add_task(client, headers, project, "Future task", due_date="2999-01-01T00:00:00Z")
    body = ask(client, headers, "Show overdue tasks").get_json()
    assert body["intent"] == "overdue"
    titles = [item["title"] for item in body["data"]]
    assert titles == ["Late task"]


def test_chatbot_overdue_none(client, user_a, project):
    headers, _ = user_a
    add_task(client, headers, project, "Future task", due_date="2999-01-01T00:00:00Z")
    body = ask(client, headers, "any overdue tasks?").get_json()
    assert body["intent"] == "overdue"
    assert body["data"] == []
    assert "no overdue" in body["answer"].lower()


def test_chatbot_overdue_for_one_person(client, user_a, user_b, project):
    headers, _ = user_a
    _, member_id = user_b
    add_task(client, headers, project, "Owner late", due_date="2020-01-01T00:00:00Z")
    add_task(client, headers, project, "Member late", due_date="2020-01-01T00:00:00Z", assignee_id=member_id)
    body = ask(client, headers, "overdue tasks of Pradeep Member").get_json()
    assert [item["title"] for item in body["data"]] == ["Member late"]


def test_chatbot_high_priority(client, user_a, project):
    headers, _ = user_a
    add_task(client, headers, project, "Big one", priority="high")
    add_task(client, headers, project, "Big but done", priority="high", status="completed")
    add_task(client, headers, project, "Small one", priority="low")
    body = ask(client, headers, "Show high priority tasks").get_json()
    assert body["intent"] == "high_priority"
    assert [item["title"] for item in body["data"]] == ["Big one"]


def test_chatbot_completed(client, user_a, project):
    headers, _ = user_a
    add_task(client, headers, project, "Finished work", status="completed")
    add_task(client, headers, project, "Open work")
    body = ask(client, headers, "Which tasks are completed?").get_json()
    assert body["intent"] == "completed"
    assert [item["title"] for item in body["data"]] == ["Finished work"]


def test_chatbot_summary(client, user_a, project):
    headers, _ = user_a
    add_task(client, headers, project, "A", status="completed")
    add_task(client, headers, project, "B", status="in_progress", priority="high")
    add_task(client, headers, project, "C", status="todo", due_date="2020-01-01T00:00:00Z")
    add_task(client, headers, project, "D", status="todo")
    body = ask(client, headers, "Give me a progress summary").get_json()
    assert body["intent"] == "summary"
    data = body["data"]
    assert data["project_count"] == 1
    assert data["task_count"] == 4
    assert data["tasks_by_status"] == {"todo": 2, "in_progress": 1, "completed": 1}
    assert data["overdue"] == 1
    assert data["high_priority_open"] == 1
    assert data["completion_percent"] == 25


def test_chatbot_summary_with_no_projects(client, user_a):
    headers, _ = user_a
    body = ask(client, headers, "summary").get_json()
    assert body["data"]["task_count"] == 0
    assert body["data"]["completion_percent"] == 0


def test_chatbot_project_filter(client, user_a, project):
    headers, _ = user_a
    other = client.post("/api/projects", json={"name": "Second project"}, headers=headers).get_json()
    add_task(client, headers, project, "In first project")
    add_task(client, headers, other, "In second project")
    body = ask(client, headers, "summary", project_id=project["id"]).get_json()
    assert body["data"]["task_count"] == 1
    everything = ask(client, headers, "summary").get_json()
    assert everything["data"]["task_count"] == 2


def test_chatbot_invalid_project_id(client, user_a):
    headers, _ = user_a
    assert ask(client, headers, "summary", project_id="not-an-id").status_code == 400


def test_chatbot_project_access_denied(client, user_a, user_b, project):
    headers_b, _ = user_b
    resp = ask(client, headers_b, "summary", project_id=project["id"])
    assert resp.status_code == 404


def test_chatbot_does_not_leak_other_projects(client, user_a, user_b, project):
    headers_a, _ = user_a
    headers_b, _ = user_b
    add_task(client, headers_a, project, "Private task of owner")
    body = ask(client, headers_b, "What are my team members doing?").get_json()
    assert "Private task of owner" not in body["answer"]
    summary = ask(client, headers_b, "summary").get_json()
    assert summary["data"]["task_count"] == 0
