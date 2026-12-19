from flask import Blueprint, current_app, jsonify
from flask_jwt_extended import jwt_required
from app.utils import (
    ApiError,
    clean_text,
    current_user_id,
    get_json_object,
    object_id_or_400,
    serialize_document,
    utc_now,
)

projects_bp = Blueprint("projects", __name__)

MAX_NAME = 150
MAX_DESCRIPTION = 2000


@projects_bp.post("")
@jwt_required()
def create_project():
    data = get_json_object()
    name = clean_text(data.get("name"), "Project name", required=True, max_len=MAX_NAME)
    description = clean_text(data.get("description"), "Description", max_len=MAX_DESCRIPTION)
    user_id = current_user_id()
    now = utc_now()
    doc = {
        "name": name,
        "description": description,
        "owner_id": user_id,
        "member_ids": [user_id],
        "created_at": now,
        "updated_at": now,
    }
    result = current_app.db.projects.insert_one(doc)
    doc["_id"] = result.inserted_id
    return jsonify(serialize_document(doc)), 201


@projects_bp.get("")
@jwt_required()
def list_projects():
    docs = current_app.db.projects.find({"member_ids": current_user_id()}).sort([("created_at", -1), ("_id", -1)])
    return jsonify([serialize_document(d) for d in docs]), 200


@projects_bp.get("/<project_id>")
@jwt_required()
def get_project(project_id):
    oid = object_id_or_400(project_id, "project")
    doc = current_app.db.projects.find_one({"_id": oid, "member_ids": current_user_id()})
    if not doc:
        raise ApiError("Project not found.", 404)
    return jsonify(serialize_document(doc)), 200


@projects_bp.patch("/<project_id>")
@jwt_required()
def update_project(project_id):
    oid = object_id_or_400(project_id, "project")
    data = get_json_object()
    updates = {}
    if "name" in data:
        updates["name"] = clean_text(data["name"], "Project name", required=True, max_len=MAX_NAME)
    if "description" in data:
        updates["description"] = clean_text(data["description"], "Description", max_len=MAX_DESCRIPTION)
    if not updates:
        raise ApiError("No supported fields supplied (name, description).")
    updates["updated_at"] = utc_now()
    result = current_app.db.projects.update_one(
        {"_id": oid, "owner_id": current_user_id()}, {"$set": updates}
    )
    if not result.matched_count:
        raise ApiError("Project not found or you are not the owner.", 404)
    updated = current_app.db.projects.find_one({"_id": oid})
    return jsonify(serialize_document(updated)), 200


@projects_bp.delete("/<project_id>")
@jwt_required()
def delete_project(project_id):
    oid = object_id_or_400(project_id, "project")
    db = current_app.db
    project = db.projects.find_one({"_id": oid, "owner_id": current_user_id()})
    if not project:
        raise ApiError("Project not found or you are not the owner.", 404)
    db.tasks.delete_many({"project_id": oid})
    db.projects.delete_one({"_id": oid})
    return jsonify({"message": "Project and its tasks deleted."}), 200
