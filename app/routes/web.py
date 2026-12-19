import os
from flask import Blueprint, send_from_directory

web_bp = Blueprint("web", __name__)

STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")


@web_bp.get("/chat")
def chat_page():
    return send_from_directory(STATIC_DIR, "chat.html")
