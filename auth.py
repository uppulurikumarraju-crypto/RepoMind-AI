
import os

from authlib.integrations.flask_client import OAuth
from flask import Blueprint, redirect, url_for, session

from database import db
from models import User


auth = Blueprint("auth", __name__)

oauth = OAuth()


def init_oauth(app):

    oauth.init_app(app)

    oauth.register(
        name="google",

        client_id=os.getenv("GOOGLE_CLIENT_ID"),

        client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),

        server_metadata_url=(
            "https://accounts.google.com/.well-known/openid-configuration"
        ),

        client_kwargs={
            "scope": "openid email profile"
        }
    )


@auth.route("/login/google")
def google_login():

    redirect_uri = url_for(
        "auth.google_callback",
        _external=True
    )

    return oauth.google.authorize_redirect(redirect_uri)


@auth.route("/login/google/callback")
def google_callback():

    token = oauth.google.authorize_access_token()

    user_info = token.get("userinfo")

    if not user_info:
        return "Google authentication failed.", 400

    google_id = user_info.get("sub")
    email = user_info.get("email")
    username = user_info.get("name")

    if not google_id or not email or not user_info.get("email_verified"):
        return "A verified Google account is required.", 400

    user = User.query.filter_by(google_id=google_id).first()

    if not user:
        user = User.query.filter_by(email=email).first()

    if not user:
        user = User(
            google_id=google_id,
            username=username,
            email=email
        )

        db.session.add(user)

    else:
        user.google_id = google_id
        user.username = username
        user.email = email

    db.session.commit()

    session.clear()

    session["user_id"] = user.id

    return redirect(url_for("home"))


# Logout using POST instead of GET
@auth.route("/logout", methods=["POST"])
def logout():

    session.clear()

    return redirect(url_for("login"))
