
from datetime import datetime

from database import db


# 1. User table
class User(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Unique Google account ID
    google_id = db.Column(
        db.String(255),
        unique=True,
        nullable=False
    )

    username = db.Column(
        db.String(100),
        nullable=True
    )

    email = db.Column(
        db.String(150),
        unique=True,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    conversations = db.relationship(
        "Conversation",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )


# 2. Conversation table
class Conversation(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    title = db.Column(
        db.String(200),
        nullable=False,
        default="New Chat"
    )

    repo_url = db.Column(
        db.String(500),
        nullable=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    messages = db.relationship(
        "Message",
        backref="conversation",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="Message.created_at"
    )


# 3. Message table
class Message(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    role = db.Column(
        db.String(20),
        nullable=False
    )

    content = db.Column(
        db.Text,
        nullable=False
    )

    conversation_id = db.Column(
        db.Integer,
        db.ForeignKey("conversation.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )
