
import os

from flask import Flask
from flask_sqlalchemy import SQLAlchemy

# Create SQLAlchemy database object
db = SQLAlchemy()


def init_database(app):

    # Create instance folder if it does not exist
    os.makedirs(app.instance_path, exist_ok=True)

    # Configure SQLite database
    database_path = os.path.join(
        app.instance_path,
        "repomind.db"
    )

    app.config["SQLALCHEMY_DATABASE_URI"] = (
        "sqlite:///" + database_path.replace("\\", "/")
    )

    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    # Connect database to Flask
    db.init_app(app)
