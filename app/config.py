import os
from dotenv import load_dotenv

load_dotenv()

DEV_SECRET = "change-this-secret"
DEV_JWT_SECRET = "change-this-jwt-secret"


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", DEV_SECRET)
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", DEV_JWT_SECRET)
    JWT_ACCESS_TOKEN_EXPIRES = 60 * 60
    MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
    MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "team_task_manager")
    JSON_SORT_KEYS = False
