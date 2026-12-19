import re
from datetime import datetime, timezone
from bson import ObjectId
from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def utc_now():
    now = datetime.now(timezone.utc)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def parse_object_id(value):
    if not isinstance(value, str):
        return None
    try:
        return ObjectId(value)
    except Exception:
        return None


def object_id_or_400(value, label):
    oid = parse_object_id(value)
    if oid is None:
        raise ApiError(f"Invalid {label} ID.", 400)
    return oid


def current_user_id():
    return ObjectId(get_jwt_identity())


def _serialize_value(value):
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat()
    if isinstance(value, list):
        return [_serialize_value(v) for v in value]
    if isinstance(value, dict):
        return {k: _serialize_value(v) for k, v in value.items()}
    return value


def serialize_document(doc):
    if not doc:
        return None
    result = dict(doc)
    result["id"] = str(result.pop("_id"))
    return {key: _serialize_value(value) for key, value in result.items()}


def error(message, status=400):
    return jsonify({"error": message}), status


def get_json_object():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Request body must be a JSON object.", 400)
    return data


def clean_text(value, label, required=False, max_len=None):
    if value is None:
        if required:
            raise ApiError(f"{label} is required.", 400)
        return ""
    if not isinstance(value, str):
        raise ApiError(f"{label} must be a string.", 400)
    value = value.strip()
    if required and not value:
        raise ApiError(f"{label} is required.", 400)
    if max_len and len(value) > max_len:
        raise ApiError(f"{label} must be at most {max_len} characters.", 400)
    return value


def parse_iso_datetime(value, label="due_date"):
    if not isinstance(value, str) or not value.strip():
        raise ApiError(f"{label} must be an ISO-8601 date/time.", 400)
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ApiError(f"{label} must be an ISO-8601 date/time.", 400)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)
