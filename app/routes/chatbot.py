import re
from datetime import timezone
from flask import Blueprint, current_app, jsonify
from flask_jwt_extended import jwt_required
from app.routes.tasks import require_project_access
from app.utils import (
    clean_text,
    current_user_id,
    get_json_object,
    object_id_or_400,
    utc_now,
)

chatbot_bp = Blueprint("chatbot", __name__)

MAX_MESSAGE = 500
MAX_LISTED = 20
SELF_WORDS = {"my", "mine", "i"}
GROUP_WORDS = {"team", "members", "everyone", "employees", "staff"}
OVERDUE_WORDS = {"overdue", "late", "delayed", "behind"}
HIGH_WORDS = {"urgent", "important", "critical"}
DONE_WORDS = {"completed", "complete", "done", "finished"}
TEAM_WORDS = {"team", "members", "member", "everyone", "who", "working", "doing", "employees", "staff"}
SUMMARY_WORDS = {"summary", "status", "progress", "overview", "report", "count", "many"}
HELP_WORDS = {"help", "hello", "hi", "hey"}

HELP_TEXT = (
    "I can answer questions about the tasks in your projects. Try:\n"
    "- What are my team members doing?\n"
    "- What is <member name> working on?\n"
    "- Show overdue tasks\n"
    "- Show high priority tasks\n"
    "- Which tasks are completed?\n"
    "- Give me a progress summary\n"
    "- What are my tasks?"
)


def words_of(text):
    return set(re.findall(r"[a-z0-9_]+", text.lower()))


def aware(value):
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def user_name(users, user_id):
    return users.get(user_id, {}).get("name", "Unknown user")


def load_context(user_id, project_id):
    db = current_app.db
    if project_id is not None:
        projects = [require_project_access(project_id, user_id)]
    else:
        projects = list(db.projects.find({"member_ids": user_id}))
    project_ids = [p["_id"] for p in projects]
    tasks = list(db.tasks.find({"project_id": {"$in": project_ids}})) if project_ids else []
    user_ids = list({t["assignee_id"] for t in tasks} | {user_id})
    users = {u["_id"]: u for u in db.users.find({"_id": {"$in": user_ids}})}
    return projects, tasks, users


def find_mentioned_users(text, words, users):
    full = [u for u in users.values() if u["name"].lower() in text]
    if not full:
        full = [
            u for u in users.values()
            if any(len(part) >= 3 and part in words for part in u["name"].lower().split())
        ]
    names = [u["name"].lower() for u in full]
    return [
        u for u in full
        if not any(u["name"].lower() != other and u["name"].lower() in other for other in names)
    ]


def task_view(task, projects_by_id, users):
    due = aware(task.get("due_date"))
    return {
        "id": str(task["_id"]),
        "title": task["title"],
        "project": projects_by_id.get(task["project_id"], {}).get("name", ""),
        "status": task["status"],
        "priority": task["priority"],
        "assignee": user_name(users, task["assignee_id"]),
        "due_date": due.isoformat() if due else None,
    }


def is_overdue(task, now):
    due = aware(task.get("due_date"))
    return bool(due) and due < now and task["status"] != "completed"


def line_for(view):
    due = f"due {view['due_date'][:10]}" if view["due_date"] else "no due date"
    return f"- {view['title']} ({view['assignee']}, {view['status']}, {view['priority']} priority, {due})"


def list_answer(heading, empty_text, views):
    if not views:
        return empty_text, []
    lines = [line_for(v) for v in views[:MAX_LISTED]]
    if len(views) > MAX_LISTED:
        lines.append(f"...and {len(views) - MAX_LISTED} more.")
    return f"{heading} ({len(views)}):\n" + "\n".join(lines), views


def team_activity(tasks, users):
    members = {}
    for task in tasks:
        entry = members.setdefault(
            task["assignee_id"],
            {"in_progress": [], "todo": 0, "completed": 0},
        )
        if task["status"] == "in_progress":
            entry["in_progress"].append(task["title"])
        elif task["status"] == "todo":
            entry["todo"] += 1
        else:
            entry["completed"] += 1
    now = utc_now()
    overdue = {}
    for task in tasks:
        if is_overdue(task, now):
            overdue[task["assignee_id"]] = overdue.get(task["assignee_id"], 0) + 1
    rows = []
    for user_id, entry in members.items():
        rows.append({
            "user_id": str(user_id),
            "name": user_name(users, user_id),
            "in_progress": entry["in_progress"],
            "todo": entry["todo"],
            "completed": entry["completed"],
            "overdue": overdue.get(user_id, 0),
        })
    rows.sort(key=lambda r: r["name"].lower())
    lines = []
    for row in rows:
        working = ", ".join(row["in_progress"]) if row["in_progress"] else "nothing in progress"
        lines.append(
            f"- {row['name']}: {working}; {row['todo']} to do, "
            f"{row['completed']} completed, {row['overdue']} overdue"
        )
    return "Here is what your team is doing:\n" + "\n".join(lines), rows


def person_activity(matched, tasks, users, projects_by_id):
    rows = []
    lines = []
    for user in matched:
        mine = [t for t in tasks if t["assignee_id"] == user["_id"]]
        views = [task_view(t, projects_by_id, users) for t in mine]
        open_views = [v for v in views if v["status"] != "completed"]
        done = len(views) - len(open_views)
        rows.append({"user_id": str(user["_id"]), "name": user["name"], "open_tasks": open_views, "completed": done})
        if open_views:
            lines.append(f"{user['name']} has {len(open_views)} open task(s) and {done} completed:")
            lines.extend(line_for(v) for v in open_views[:MAX_LISTED])
        else:
            lines.append(f"{user['name']} has no open tasks and {done} completed.")
    return "\n".join(lines), rows


def summary(tasks, projects, users):
    now = utc_now()
    by_status = {"todo": 0, "in_progress": 0, "completed": 0}
    for task in tasks:
        by_status[task["status"]] += 1
    overdue = sum(1 for t in tasks if is_overdue(t, now))
    high_open = sum(1 for t in tasks if t["priority"] == "high" and t["status"] != "completed")
    total = len(tasks)
    percent = round(by_status["completed"] * 100 / total) if total else 0
    data = {
        "project_count": len(projects),
        "task_count": total,
        "tasks_by_status": by_status,
        "overdue": overdue,
        "high_priority_open": high_open,
        "completion_percent": percent,
    }
    answer = (
        f"{len(projects)} project(s), {total} task(s): {by_status['todo']} to do, "
        f"{by_status['in_progress']} in progress, {by_status['completed']} completed "
        f"({percent}% done). {overdue} overdue, {high_open} high priority still open."
    )
    return answer, data


def answer_question(message, user_id, projects, tasks, users):
    text = message.lower()
    words = words_of(text)
    projects_by_id = {p["_id"]: p for p in projects}
    now = utc_now()
    if words & HELP_WORDS and not words & (TEAM_WORDS | OVERDUE_WORDS | DONE_WORDS | SUMMARY_WORDS):
        return "help", HELP_TEXT, None
    matched = find_mentioned_users(text, words, users)
    about_self = bool(words & SELF_WORDS) or "to me" in text or "for me" in text
    if about_self and not words & GROUP_WORDS and user_id in users and users[user_id] not in matched:
        matched.append(users[user_id])
    scope = tasks
    if matched:
        matched_ids = {u["_id"] for u in matched}
        scope = [t for t in tasks if t["assignee_id"] in matched_ids]
    if words & OVERDUE_WORDS or "past due" in text:
        views = [task_view(t, projects_by_id, users) for t in scope if is_overdue(t, now)]
        answer, data = list_answer("Overdue tasks", "There are no overdue tasks.", views)
        return "overdue", answer, data
    if words & HIGH_WORDS or "high priority" in text:
        views = [
            task_view(t, projects_by_id, users)
            for t in scope if t["priority"] == "high" and t["status"] != "completed"
        ]
        answer, data = list_answer("High priority open tasks", "There are no open high priority tasks.", views)
        return "high_priority", answer, data
    if words & DONE_WORDS:
        views = [task_view(t, projects_by_id, users) for t in scope if t["status"] == "completed"]
        answer, data = list_answer("Completed tasks", "No tasks have been completed yet.", views)
        return "completed", answer, data
    if matched:
        answer, data = person_activity(matched, tasks, users, projects_by_id)
        return "person_activity", answer, data
    if words & SUMMARY_WORDS:
        answer, data = summary(scope, projects, users)
        return "summary", answer, data
    if words & TEAM_WORDS:
        if not tasks:
            return "team_activity", "There are no tasks yet in your projects.", []
        answer, data = team_activity(tasks, users)
        return "team_activity", answer, data
    return "unknown", "Sorry, I did not understand that.\n" + HELP_TEXT, None


@chatbot_bp.post("/ask")
@jwt_required()
def ask():
    data = get_json_object()
    message = clean_text(data.get("message"), "Message", required=True, max_len=MAX_MESSAGE)
    project_id = object_id_or_400(data["project_id"], "project") if data.get("project_id") else None
    user_id = current_user_id()
    projects, tasks, users = load_context(user_id, project_id)
    intent, answer, payload = answer_question(message, user_id, projects, tasks, users)
    return jsonify({"message": message, "intent": intent, "answer": answer, "data": payload}), 200
