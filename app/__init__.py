import logging
import uuid
from datetime import timezone
from flask import Flask, g, jsonify, request
from flask_jwt_extended import JWTManager
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from werkzeug.exceptions import HTTPException
from .config import DEV_JWT_SECRET, DEV_SECRET, Config
from .routes.auth import auth_bp
from .routes.chatbot import chatbot_bp
from .routes.projects import projects_bp
from .routes.tasks import tasks_bp
from .routes.web import web_bp
from .utils import ApiError

logger = logging.getLogger("team_task_manager")


def ensure_indexes(db):
    db.users.create_index("email", unique=True)
    db.projects.create_index([("owner_id", 1), ("created_at", -1)])
    db.tasks.create_index([("project_id", 1), ("status", 1)])
    db.tasks.create_index([("assignee_id", 1), ("due_date", 1)])


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    if not app.config.get("TESTING"):
        logging.basicConfig(level=logging.INFO)
        if app.config["SECRET_KEY"] == DEV_SECRET or app.config["JWT_SECRET_KEY"] == DEV_JWT_SECRET:
            logger.warning("Using development default secrets - set SECRET_KEY and JWT_SECRET_KEY.")
    client = app.config.get("MONGO_CLIENT")
    if client is None:
        client = MongoClient(
            app.config["MONGO_URI"],
            serverSelectionTimeoutMS=5000,
            tz_aware=True,
            tzinfo=timezone.utc,
        )
    app.mongo_client = client
    app.db = client[app.config["MONGO_DB_NAME"]]
    try:
        ensure_indexes(app.db)
    except PyMongoError:
        logger.warning("Could not create MongoDB indexes at startup; is MongoDB reachable?")
    jwt = JWTManager(app)
    register_jwt_handlers(jwt)
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(projects_bp, url_prefix="/api/projects")
    app.register_blueprint(tasks_bp, url_prefix="/api")
    app.register_blueprint(chatbot_bp, url_prefix="/api/chatbot")
    app.register_blueprint(web_bp)

    @app.before_request
    def assign_request_id():
        g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex

    @app.after_request
    def add_request_id(response):
        response.headers["X-Request-ID"] = getattr(g, "request_id", "-")
        return response

    @app.get("/health")
    def health():
        try:
            app.db.command("ping")
            return jsonify({"status": "ok", "database": "connected"}), 200
        except PyMongoError:
            return jsonify({"status": "degraded", "database": "unavailable"}), 503
    register_error_handlers(app)
    return app


def register_jwt_handlers(jwt):
    @jwt.unauthorized_loader
    def missing_token(_reason):
        return jsonify({"error": "Authentication required: missing or malformed Bearer token."}), 401

    @jwt.invalid_token_loader
    def invalid_token(_reason):
        return jsonify({"error": "Invalid authentication token."}), 401

    @jwt.expired_token_loader
    def expired_token(_header, _payload):
        return jsonify({"error": "Authentication token has expired."}), 401


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(exc):
        return jsonify({"error": exc.message}), exc.status

    @app.errorhandler(HTTPException)
    def handle_http_error(exc):
        messages = {
            400: "Bad request",
            404: "Resource not found",
            405: "Method not allowed",
            415: "Unsupported media type",
        }
        message = messages.get(exc.code, exc.name)
        return jsonify({"error": message}), exc.code

    @app.errorhandler(PyMongoError)
    def handle_db_error(exc):
        logger.exception("Database error [request_id=%s]", getattr(g, "request_id", "-"))
        return jsonify({"error": "Database unavailable. Please try again later."}), 503

    @app.errorhandler(Exception)
    def handle_unexpected(exc):
        logger.exception("Unhandled error [request_id=%s]", getattr(g, "request_id", "-"))
        return jsonify({"error": "Internal server error"}), 500
