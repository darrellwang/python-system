"""Flask configuration."""
from decouple import config


class Config:
    SECRET_KEY = config("SECRET_KEY", default="flask-dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = config(
        "DATABASE_URL", default="sqlite:///orders.db"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
