
import os

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def init_database(app):
    database_url = os.getenv("DATABASE_URL")

    if database_url:
        if database_url.startswith("postgres://"):
            database_url = database_url.replace(
                "postgres://",
                "postgresql://",
                1
            )

        # Explicitly use psycopg2 (already installed).
        if database_url.startswith("postgresql://"):
            database_url = database_url.replace(
                "postgresql://",
                "postgresql+psycopg2://",
                1
            )

        app.config["SQLALCHEMY_DATABASE_URI"] = database_url

        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
            "connect_args": {
                "sslmode": "require"
            },
            "pool_pre_ping": True
        }

        print("Database: Supabase PostgreSQL")

    else:
        os.makedirs(app.instance_path, exist_ok=True)

        database_path = os.path.join(
            app.instance_path,
            "repomind.db"
        )

        app.config["SQLALCHEMY_DATABASE_URI"] = (
            "sqlite:///" + database_path.replace("\\", "/")
        )

        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
            "connect_args": {
                "check_same_thread": False
            }
        }

        print("Database: Local SQLite")

    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)
