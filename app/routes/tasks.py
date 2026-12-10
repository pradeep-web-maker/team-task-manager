from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import jwt_required
from app.utils import (
    ApiError,
    clean_text,
    current_user_id,
    get_json_object,
    object_id_or_400,
    parse_iso_datetime,
    parse_object_id,
    serialize_document,
    utc_now,
)

tasks_bp = Blueprint("tasks", __name__)

STATUSES = ("todo", "in_progress", "completed")
PRIORITIES = ("low", "medium", "high")
MAX_TITLE = 200
MAX_DESCRIPTION = 5000


def accessible_project(project_id, user_id):
    return current_app.db.projects.find_one({"_id": project_id, "member_ids": user_id})


def require_project_access(project_id, user_id):
    project = accessible_project(project_id, user_id)
    if not project:
        raise ApiError("Project not found or access denied.", 404)
    return project


def require_assignee(value):
    aid = parse_object_id(value)
    if aid is None:
        raise ApiError("assignee_id must be a valid user ID.", 400)
    if not current_app.db.users.find_one({"_id": aid}, {"_id": 1}):
        raise ApiError("Assignee does not exist.", 400)
    return aid


def validate_status(value):
    if value not in STATUSES:
        raise ApiError("Status must be todo, in_progress or completed.", 400)
    return value


def validate_priority(value):
    if value not in PRIORITIES:
        raise ApiError("Priority must be low, medium or high.", 400)
    return value


@tasks_bp.post("/projects/<project_id>/tasks")
@jwt_required()
def create_task(project_id):
    pid = object_id_or_400(project_id, "project")
    user_id = current_user_id()
    require_project_access(pid, user_id)
    data = get_json_object()
    title = clean_text(data.get("title"), "Task title", required=True, max_len=MAX_TITLE)
    description = clean_text(data.get("description"), "Description", max_len=MAX_DESCRIPTION)
    priority = validate_priority(data["priority"]) if "priority" in data else "medium"
    status = validate_status(data["status"]) if "status" in data else "todo"
    assignee_id = require_assignee(data["assignee_id"]) if data.get("assignee_id") else user_id
    due_date = parse_iso_datetime(data["due_date"]) if data.get("due_date") else None
    now = utc_now()
    doc = {
        "project_id": pid,
        "title": title,
        "description": description,
        "status": status,
        "priority": priority,
        "assignee_id": assignee_id,
        "created_by": user_id,
        "due_date": due_date,
        "created_at": now,
        "updated_at": now,
    }
    result = current_app.db.tasks.insert_one(doc)
    doc["_id"] = result.inserted_id
    return jsonify(serialize_document(doc)), 201


@tasks_bp.get("/projects/<project_id>/tasks")
@jwt_required()
def list_tasks(project_id):
    pid = object_id_or_400(project_id, "project")
    require_project_access(pid, current_user_id())
    query = {"project_id": pid}
    status = request.args.get("status")
    priority = request.args.get("priority")
    if status:
        query["status"] = validate_status(status)
    if priority:
        query["priority"] = validate_priority(priority)
    page = max(request.args.get("page", 1, type=int), 1)
    limit = min(max(request.args.get("limit", 10, type=int), 1), 100)
    tasks = current_app.db.tasks
    total = tasks.count_documents(query)
    cursor = tasks.find(query).sort([("created_at", -1), ("_id", -1)]).skip((page - 1) * limit).limit(limit)
    return jsonify({
        "items": [serialize_document(d) for d in cursor],
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "pages": (total + limit - 1) // limit,
        },
    }), 200


@tasks_bp.patch("/tasks/<task_id>")
@jwt_required()
def update_task(task_id):
    tid = object_id_or_400(task_id, "task")
    user_id = current_user_id()
    task = current_app.db.tasks.find_one({"_id": tid})
    if not task or not accessible_project(task["project_id"], user_id):
        raise ApiError("Task not found or access denied.", 404)
    data = get_json_object()
    updates = {}
    if "title" in data:
        updates["title"] = clean_text(data["title"], "Task title", required=True, max_len=MAX_TITLE)
    if "description" in data:
        updates["description"] = clean_text(data["description"], "Description", max_len=MAX_DESCRIPTION)
    if "status" in data:
        updates["status"] = validate_status(data["status"])
    if "priority" in data:
        updates["priority"] = validate_priority(data["priority"])
    if "assignee_id" in data:
        updates["assignee_id"] = require_assignee(data["assignee_id"])
    if "due_date" in data:
        updates["due_date"] = parse_iso_datetime(data["due_date"]) if data["due_date"] else None
    if not updates:
        raise ApiError(
            "No supported fields supplied (title, description, status, priority, assignee_id, due_date)."
        )
    updates["updated_at"] = utc_now()
    current_app.db.tasks.update_one({"_id": tid}, {"$set": updates})
    updated = current_app.db.tasks.find_one({"_id": tid})
    return jsonify(serialize_document(updated)), 200


@tasks_bp.delete("/tasks/<task_id>")
@jwt_required()
def delete_task(task_id):
    tid = object_id_or_400(task_id, "task")
    task = current_app.db.tasks.find_one({"_id": tid})
    if not task or not accessible_project(task["project_id"], current_user_id()):
        raise ApiError("Task not found or access denied.", 404)
    current_app.db.tasks.delete_one({"_id": tid})
    return jsonify({"message": "Task deleted."}), 200


@tasks_bp.get("/dashboard")
@jwt_required()
def dashboard():
    user_id = current_user_id()
    projects = current_app.db.projects.find({"member_ids": user_id}, {"_id": 1})
    project_ids = [p["_id"] for p in projects]
    pipeline = [
        {"$match": {"project_id": {"$in": project_ids}}},
        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
    ]
    counts = {row["_id"]: row["count"] for row in current_app.db.tasks.aggregate(pipeline)}
    return jsonify({
        "project_count": len(project_ids),
        "task_count": sum(counts.values()),
        "tasks_by_status": {status: counts.get(status, 0) for status in STATUSES},
    }), 200
