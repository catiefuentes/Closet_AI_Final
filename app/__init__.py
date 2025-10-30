from flask import Flask
from dotenv import load_dotenv
import os, pathlib
from logging.config import fileConfig
from .db import init_db

def create_app():
    project_root = pathlib.Path(__file__).resolve().parents[1]
    load_dotenv(project_root / ".env")

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static"
    )
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret")

    logging_conf = os.path.join(os.path.dirname(__file__), "logging.conf")
    if os.path.exists(logging_conf):
        fileConfig(logging_conf)

    init_db()

    from .routes import bp
    app.register_blueprint(bp)
    return app

