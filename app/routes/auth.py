from flask import Blueprint, current_app, jsonify
from flask_jwt_extended import create_access_token, jwt_required
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash
from app.utils import (
    EMAIL_RE,
    ApiError,
    clean_text,
    current_user_id,
    error,
    get_json_object,
    serialize_document,
    utc_now,
)

auth_bp = Blueprint("auth", __name__)

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


@auth_bp.post("/register")
def register():
    data = get_json_object()
    name = clean_text(data.get("name"), "Name", required=True, max_len=100)
    email = clean_text(data.get("email"), "Email", required=True, max_len=254).lower()
    password = data.get("password")
    if not EMAIL_RE.match(email):
        raise ApiError("A valid email address is required.")
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise ApiError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ApiError(f"Password must be at most {MAX_PASSWORD_LENGTH} characters.")
    user = {
        "name": name,
        "email": email,
        "password_hash": generate_password_hash(password),
        "created_at": utc_now(),
    }
    try:
        result = current_app.db.users.insert_one(user)
    except DuplicateKeyError:
        return error("An account with this email already exists.", 409)
    return jsonify({"id": str(result.inserted_id), "name": name, "email": email}), 201


@auth_bp.post("/login")
def login():
    data = get_json_object()
    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return error("Invalid email or password.", 401)
    user = current_app.db.users.find_one({"email": email.strip().lower()})
    if not user or not check_password_hash(user["password_hash"], password):
        return error("Invalid email or password.", 401)
    token = create_access_token(identity=str(user["_id"]))
    return jsonify({"access_token": token, "token_type": "Bearer"}), 200


@auth_bp.get("/me")
@jwt_required()
def me():
    user = current_app.db.users.find_one({"_id": current_user_id()}, {"password_hash": 0})
    if not user:
        return error("User not found.", 404)
    return jsonify(serialize_document(user)), 200
